import { expect, test } from '@playwright/test';

const API = 'http://127.0.0.1:48000/api';

test.beforeEach(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

test('critical case resolves through governed approval', async ({ page, request }, info) => {
  const errors: string[] = [];
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto('/');
  await expect(page.getByText('Procurement exception health')).toBeVisible();
  if (info.project.name === 'desktop') await page.screenshot({ path: '../docs/screenshots/overview-desktop.png', fullPage: true });
  await page.getByText('Exception inbox').click();
  await page.getByText('Critical late PO threatens Line 4').click();
  await expect(page.getByText('$185,000')).toBeVisible();
  const caseId = new URL(page.url()).pathname.split('/').pop()!;
  await page.getByRole('button', { name: 'Run investigation' }).click();
  await expect(page.getByText('Resolution recommendation')).toBeVisible();
  if (info.project.name === 'desktop') await page.screenshot({ path: '../docs/screenshots/case-workspace-desktop.png', fullPage: true });
  await page.getByRole('button', { name: 'Send to approval' }).click();
  await expect(page.getByText('awaiting approval', { exact: true })).toBeVisible();
  await page.getByText('Approvals', { exact: true }).click();
  await page.getByRole('button', { name: 'Approve exact payload' }).click();
  await expect(page.getByText('Approved actions')).toBeVisible();
  const actions = await (await request.get(`${API}/cases/${caseId}/approved-actions`)).json();
  for (const [index, action] of actions.entries()) {
    const result = await request.post(`${API}/actions/execute`, {
      headers: { 'Idempotency-Key': `browser-${info.project.name}-${index}` },
      data: { approved_action_id: action.id },
    });
    expect(result.ok(), await result.text()).toBeTruthy();
  }
  const state = await (await request.get(`${API}/cases/${caseId}`)).json();
  expect(state.workflow_state).toBe('completed');
  await page.reload();
  await expect(page.getByText('completed', { exact: true })).toBeVisible();
  await page.getByText('Audit & policies').click();
  await expect(page.getByText('action execution').first()).toBeVisible();
  expect(errors).toEqual([]);
});

test('responsive inbox is usable', async ({ page }, info) => {
  await page.goto('/cases');
  await expect(page.getByPlaceholder(/Search supplier/)).toBeVisible();
  await expect(page.getByText('Critical late PO threatens Line 4')).toBeVisible();
  if (info.project.name === 'mobile') await page.screenshot({ path: '../docs/screenshots/inbox-mobile.png', fullPage: true });
});

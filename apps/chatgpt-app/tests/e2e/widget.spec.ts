import { expect, test } from "@playwright/test";

async function approveAndExecute(page:any,fixture="success"){
 const errors:string[]=[];page.on("console",(msg:any)=>{if(msg.type()==="error")errors.push(msg.text())});
 await page.goto(`/?fixture=${fixture}`);await page.getByRole("button",{name:/Open Critical late/}).click();await page.getByRole("button",{name:"Run investigation"}).click();await expect(page.getByText(/Policy-backed recommendation · Version 1/)).toBeVisible();
 await page.getByRole("button",{name:"Request human approval"}).click();await page.getByRole("button",{name:"Confirm action"}).click();await page.getByRole("button",{name:"Approve as Maya Chen"}).click();await page.getByRole("button",{name:"Confirm action"}).click();await page.getByRole("button",{name:"Execute simulated action"}).click();await page.getByRole("button",{name:"Confirm action"}).click();
 if(fixture==="failure"){await expect(page.getByText("Retryable simulated failure")).toBeVisible();await page.getByRole("button",{name:"Retry safely"}).click();await page.getByRole("button",{name:"Confirm action"}).click()}
 await expect(page.getByText("Simulated action completed")).toBeVisible();await page.getByRole("button",{name:/View correlated/}).click();await expect(page.getByText("Case activity")).toBeVisible();expect(errors).toEqual([]);
}
test("governed success flow",async({page},info)=>{await approveAndExecute(page);await page.screenshot({path:`../../docs/screenshots/chatgpt-widget-${info.project.name}.png`,fullPage:true})});
test("failure retries safely",async({page})=>{await approveAndExecute(page,"failure");await expect(page.getByText("retry")).toBeVisible()});

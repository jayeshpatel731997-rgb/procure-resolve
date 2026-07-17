import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  root: "widget",
  plugins: [react()],
  build: { outDir: "../dist", emptyOutDir: true },
  test: { root: ".", globals: true, environment: "jsdom", setupFiles: "tests/setup.ts", include: ["tests/**/*.test.ts", "tests/**/*.test.tsx"] },
});

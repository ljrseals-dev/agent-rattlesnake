import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: { environment: "node", globals: true, setupFiles: ["./tests/setup-opfs.ts"] },
  server: {
    headers: {
      // Not required for our architecture, but harmless and future-proof.
      "Cross-Origin-Opener-Policy": "same-origin",
    },
  },
});

import { defineConfig } from "vitepress";

export default defineConfig({
  title: "Token Ledger",
  description: "LLM inference prices over HTTP and MCP",
  base: "/docs/",
  themeConfig: {
    nav: [
      { text: "App", link: "https://token-ledger.havesomecode.io/" },
      { text: "Swagger", link: "https://token-ledger.havesomecode.io/docs/swagger.html" },
      { text: "MCP inspector", link: "https://token-ledger.havesomecode.io/docs/mcp-inspector.html" },
    ],
    sidebar: [
      { text: "Start", link: "/" },
      { text: "HTTP API", link: "/api" },
      { text: "MCP", link: "/mcp" },
    ],
    socialLinks: [],
  },
});

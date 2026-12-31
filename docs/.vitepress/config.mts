import { defineConfig } from "vitepress";

export default defineConfig({
  title: "Token Ledger",
  description: "LLM inference prices over HTTP and MCP",
  base: "/docs/",
  themeConfig: {
    nav: [
      { text: "App", link: "pathname:///", target: "_self" },
      { text: "Swagger", link: "pathname:///docs/swagger.html", target: "_self" },
      { text: "MCP inspector", link: "pathname:///inspector/", target: "_self" },
    ],
    sidebar: [
      { text: "Start", link: "/" },
      { text: "HTTP API", link: "/api" },
      { text: "MCP", link: "/mcp" },
    ],
    socialLinks: [],
  },
});

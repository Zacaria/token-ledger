import { createRoot } from "react-dom/client"
import { MotionConfig } from "motion/react"
import "@fontsource/dm-sans/latin-400.css"
import "@fontsource/dm-sans/latin-600.css"
import "@fontsource/instrument-serif/latin-400.css"
import "@fontsource/instrument-serif/latin-400-italic.css"
import "./style.css"
import App from "./App"

createRoot(document.getElementById("root")!).render(
  <MotionConfig reducedMotion="user">
    <App />
  </MotionConfig>,
)

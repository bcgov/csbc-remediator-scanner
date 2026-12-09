let theme = "dark"
try { if (localStorage.getItem("csbc-theme") === "light") theme = "light" } catch { /* storage disabled: default to dark */ }
document.documentElement.dataset.theme = theme
import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import { App } from "./App"

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

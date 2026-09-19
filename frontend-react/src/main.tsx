import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App";
document.body.classList.toggle("light-theme", localStorage.getItem("ssb-theme") !== "dark");
createRoot(document.getElementById("app")!).render(<StrictMode><App /></StrictMode>);

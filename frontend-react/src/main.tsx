import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App";
if (localStorage.getItem("ssb-theme") !== "dark") document.body.classList.add("light-theme");
createRoot(document.getElementById("app")!).render(<StrictMode><App /></StrictMode>);

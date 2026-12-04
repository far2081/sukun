import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { SW_UPDATE_EVENT } from "./hooks/usePwaInstall";
import "./index.css";

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    void navigator.serviceWorker
      .register("/sw.js")
      .then((registration) => {
        if (registration.waiting) {
          window.dispatchEvent(
            new CustomEvent(SW_UPDATE_EVENT, { detail: registration.waiting })
          );
        }

        registration.addEventListener("updatefound", () => {
          const newWorker = registration.installing;
          if (!newWorker) return;
          newWorker.addEventListener("statechange", () => {
            if (newWorker.state === "installed" && navigator.serviceWorker.controller) {
              window.dispatchEvent(
                new CustomEvent(SW_UPDATE_EVENT, { detail: newWorker })
              );
            }
          });
        });
      })
      .catch(() => undefined);
  });
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);

function dismissToast(toast) {
    if (toast.dataset.dismissed === "true") {
        return;
    }

    toast.dataset.dismissed = "true";
    toast.classList.add("toast--leaving");
    window.setTimeout(() => toast.remove(), 200);
}

document.querySelectorAll("[data-toast]").forEach((toast) => {
    const dismissButton = toast.querySelector("[data-toast-dismiss]");
    dismissButton.addEventListener("click", () => dismissToast(toast));

    if (!toast.classList.contains("toast--error")) {
        window.setTimeout(() => dismissToast(toast), 6500);
    }
});

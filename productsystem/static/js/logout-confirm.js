const logoutDialog = document.querySelector("[data-logout-dialog]");

if (
    logoutDialog instanceof HTMLDialogElement
    && typeof logoutDialog.showModal === "function"
) {
    const cancelButton = logoutDialog.querySelector("[data-logout-cancel]");
    const confirmButton = logoutDialog.querySelector("[data-logout-confirm]");
    let pendingLogoutForm = null;

    document.querySelectorAll("[data-logout-form]").forEach((form) => {
        if (!(form instanceof HTMLFormElement)) {
            return;
        }

        form.addEventListener("submit", (event) => {
            if (form.dataset.logoutConfirmed === "true") {
                delete form.dataset.logoutConfirmed;
                return;
            }

            event.preventDefault();
            pendingLogoutForm = form;
            if (!logoutDialog.open) {
                logoutDialog.showModal();
            }
        });
    });

    cancelButton.addEventListener("click", () => {
        pendingLogoutForm = null;
        logoutDialog.close();
    });

    confirmButton.addEventListener("click", () => {
        if (!(pendingLogoutForm instanceof HTMLFormElement)) {
            logoutDialog.close();
            return;
        }

        const form = pendingLogoutForm;
        pendingLogoutForm = null;
        form.dataset.logoutConfirmed = "true";
        logoutDialog.close();
        form.requestSubmit();
    });

    logoutDialog.addEventListener("cancel", () => {
        pendingLogoutForm = null;
    });

    logoutDialog.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            event.preventDefault();
            pendingLogoutForm = null;
            logoutDialog.close();
        }
    });

    logoutDialog.addEventListener("click", (event) => {
        if (event.target === logoutDialog) {
            pendingLogoutForm = null;
            logoutDialog.close();
        }
    });
}

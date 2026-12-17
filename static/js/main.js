/**
 * Client-side UI interactions for the Student Management System.
 */
document.addEventListener("DOMContentLoaded", () => {
    // 1. Mobile sidebar drawer toggle
    const sidebar = document.getElementById("sidebar");
    const overlay = document.getElementById("sidebarOverlay");
    const menuToggle = document.getElementById("menuToggle");

    function closeSidebar() {
        if (sidebar) sidebar.classList.remove("open");
        if (overlay) overlay.classList.remove("open");
    }

    if (menuToggle && sidebar && overlay) {
        menuToggle.addEventListener("click", () => {
            sidebar.classList.toggle("open");
            overlay.classList.toggle("open");
        });
        overlay.addEventListener("click", closeSidebar);
    }

    // 2. Dismissible flash alerts
    document.querySelectorAll(".alert-close").forEach((btn) => {
        btn.addEventListener("click", () => {
            const alert = btn.closest(".alert");
            if (alert) alert.remove();
        });
    });

    // 3. Show / hide password toggle on login page
    document.querySelectorAll(".toggle-password").forEach((btn) => {
        btn.addEventListener("click", () => {
            const targetId = btn.getAttribute("data-target");
            const input = targetId ? document.getElementById(targetId) : null;
            if (!input) return;

            const isPassword = input.type === "password";
            input.type = isPassword ? "text" : "password";
            btn.textContent = isPassword ? "Hide" : "Show";
            btn.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
        });
    });

    // 4. Auto-submit department filter on change for quick filtering
    const departmentFilter = document.getElementById("departmentFilter");
    if (departmentFilter && departmentFilter.form) {
        departmentFilter.addEventListener("change", () => {
            departmentFilter.form.submit();
        });
    }

    // 5. Delete confirmation modal
    const deleteModal = document.getElementById("deleteModal");
    const deleteForm = document.getElementById("deleteConfirmForm");
    const deleteStudentName = document.getElementById("deleteStudentName");
    const deleteStudentId = document.getElementById("deleteStudentId");
    const cancelDeleteBtn = document.getElementById("cancelDeleteBtn");
    const cancelDeleteIcon = document.getElementById("cancelDeleteIcon");

    function openDeleteModal(url, name, studentId) {
        if (!deleteModal || !deleteForm) return;
        deleteForm.action = url;
        if (deleteStudentName) deleteStudentName.textContent = name;
        if (deleteStudentId) deleteStudentId.textContent = studentId;
        deleteModal.hidden = false;
        deleteModal.setAttribute("aria-hidden", "false");
    }

    function closeDeleteModal() {
        if (!deleteModal) return;
        deleteModal.hidden = true;
        deleteModal.setAttribute("aria-hidden", "true");
    }

    document.querySelectorAll(".js-delete-trigger").forEach((trigger) => {
        trigger.addEventListener("click", () => {
            openDeleteModal(
                trigger.getAttribute("data-delete-url") || "",
                trigger.getAttribute("data-student-name") || "this student",
                trigger.getAttribute("data-student-id") || ""
            );
        });
    });

    if (cancelDeleteBtn) cancelDeleteBtn.addEventListener("click", closeDeleteModal);
    if (cancelDeleteIcon) cancelDeleteIcon.addEventListener("click", closeDeleteModal);
    if (deleteModal) {
        deleteModal.addEventListener("click", (event) => {
            if (event.target === deleteModal) {
                closeDeleteModal();
            }
        });
    }

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            closeDeleteModal();
            closeSidebar();
        }
    });
});

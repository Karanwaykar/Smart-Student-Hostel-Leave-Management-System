document.addEventListener("DOMContentLoaded", () => {
    // 1. Auto-dismiss flash alerts after 4 seconds
    const alerts = document.querySelectorAll(".alert");
    alerts.forEach((alert) => {
        setTimeout(() => {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
            bsAlert.close();
        }, 4000);
    });

    // 2. Leave Form Date Validation & Duration Calculator (Student Dashboard)
    const fromDateInput = document.querySelector('input[name="from_date"]');
    const toDateInput = document.querySelector('input[name="to_date"]');

    if (fromDateInput && toDateInput) {
        const today = new Date().toISOString().split("T")[0];
        fromDateInput.setAttribute("min", today);
        toDateInput.setAttribute("min", today);

        // Create live duration badge below date fields
        const durationBadge = document.createElement("small");
        durationBadge.className = "text-primary fw-semibold d-block mb-2";
        toDateInput.closest(".row").after(durationBadge);

        const updateDuration = () => {
            if (fromDateInput.value) {
                toDateInput.setAttribute("min", fromDateInput.value);
            }
            if (fromDateInput.value && toDateInput.value) {
                const start = new Date(fromDateInput.value);
                const end = new Date(toDateInput.value);
                const diffDays = Math.round((end - start) / (1000 * 60 * 60 * 24)) + 1;

                if (diffDays > 0) {
                    durationBadge.textContent = `Total Leave Duration: ${diffDays} day(s)`;
                    durationBadge.className = "text-primary fw-semibold d-block mb-2";
                } else {
                    durationBadge.textContent = "Error: 'To Date' cannot be before 'From Date'.";
                    durationBadge.className = "text-danger fw-semibold d-block mb-2";
                }
            }
        };

        fromDateInput.addEventListener("change", updateDuration);
        toDateInput.addEventListener("change", updateDuration);
    }

    // 3. Live Character Counter on Textareas
    const textareas = document.querySelectorAll("textarea");
    textareas.forEach((textarea) => {
        const maxLen = 250;
        textarea.setAttribute("maxlength", maxLen);

        const counter = document.createElement("small");
        counter.className = "text-muted float-end";
        counter.textContent = `0 / ${maxLen}`;
        textarea.after(counter);

        textarea.addEventListener("input", () => {
            counter.textContent = `${textarea.value.length} / ${maxLen}`;
        });
    });

    // 4. Live Search Filter for Dashboard Tables
    const tables = document.querySelectorAll(".table");
    tables.forEach((table, index) => {
        const cardHeader = table.closest(".card")?.querySelector(".card-header");
        if (!cardHeader) return;

        cardHeader.classList.add("d-flex", "justify-content-between", "align-items-center", "flex-wrap", "gap-2");

        const searchInput = document.createElement("input");
        searchInput.type = "text";
        searchInput.placeholder = "Search records...";
        searchInput.className = "form-control form-control-sm w-auto";
        searchInput.style.minWidth = "200px";
        searchInput.id = `tableSearch_${index}`;

        cardHeader.appendChild(searchInput);

        searchInput.addEventListener("keyup", () => {
            const filter = searchInput.value.toLowerCase();
            const rows = table.querySelectorAll("tbody tr");

            rows.forEach((row) => {
                const text = row.textContent.toLowerCase();
                row.style.display = text.includes(filter) ? "" : "none";
            });
        });
    });

    // 5. Confirmation Prompt on Warden Approve / Reject Actions
    const decisionButtons = document.querySelectorAll('button[name="decision"]');
    decisionButtons.forEach((btn) => {
        btn.addEventListener("click", (e) => {
            const action = btn.value;
            const confirmed = confirm(`Are you sure you want to mark this leave request as "${action}"?`);
            if (!confirmed) {
                e.preventDefault();
            }
        });
    });
});
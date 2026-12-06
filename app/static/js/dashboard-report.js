(function () {
    "use strict";

    let activeRequest;

    function revealSelected(panel) {
        for (const chart of panel.querySelectorAll("[data-report-series]")) {
            const selected = chart.querySelector('[aria-pressed="true"]');
            const scroller = chart.querySelector(".report-column-scroll");
            if (!selected || !scroller) { continue; }
            const column = selected.getBoundingClientRect();
            const viewport = scroller.getBoundingClientRect();
            if (column.right > viewport.right) {
                scroller.scrollLeft += Math.ceil(column.right - viewport.right);
            } else if (column.left < viewport.left) {
                scroller.scrollLeft -= Math.ceil(viewport.left - column.left);
            }
        }
    }

    function openLinkedSection() {
        const id = window.location.hash.slice(1);
        if (id === "analytics" || id === "dashboard-reports") {
            const section = document.getElementById(id);
            if (section) { section.open = true; }
        }
    }

    openLinkedSection();
    window.addEventListener("hashchange", openLinkedSection);

    const report = document.getElementById("dashboard-reports");
    if (report) {
        window.requestAnimationFrame(() => revealSelected(report));
        document.fonts.ready.then(() => {
            if (report.isConnected) { revealSelected(report); }
        });
    }

    async function refresh(form) {
        const params = new URLSearchParams(new FormData(form));
        for (const key of ["period", "compare"]) {
            const value = params.get(key);
            if (params.get("view") === "monthly" && /^\d{4}$/.test(value)) {
                params.set(key, value + "-01");
            }
        }
        if (activeRequest) { activeRequest.abort(); }
        if (params.get("view") === "yearly" && form.elements.period.type === "month") {
            const year = params.get("period")?.slice(0, 4);
            if (year && params.get("compare")?.slice(0, 4) === year && Number(year) > 1900) {
                params.set("compare", String(Number(year) - 1));
            }
        }
        const request = new AbortController();
        activeRequest = request;
        const panel = form.closest("#dashboard-reports");
        panel.setAttribute("aria-busy", "true");
        try {
            const response = await fetch("/dashboard/report?" + params, { signal: request.signal });
            if (!response.ok) { throw new Error("Report request failed."); }
            const fragment = new DOMParser().parseFromString(await response.text(), "text/html");
            const replacement = fragment.getElementById("dashboard-reports");
            if (!replacement || !panel.isConnected) { return; }
            if (request.signal.aborted) { return; }
            const focus = document.activeElement;
            const focusId = focus?.id;
            const focusPeriod = focus?.dataset.reportPeriod;
            const focusSeries = focus?.closest("[data-report-series]")?.dataset.reportSeries;
            replacement.open = panel.open;
            panel.replaceWith(replacement);
            revealSelected(replacement);
            window.history.replaceState(null, "", "/?" + params + "#dashboard-reports");
            if (focusId) { replacement.querySelector("#" + CSS.escape(focusId))?.focus({preventScroll: true}); }
            if (focusPeriod && focusSeries) {
                const series = replacement.querySelector('[data-report-series="' + CSS.escape(focusSeries) + '"]');
                series?.querySelector('[data-report-period="' + CSS.escape(focusPeriod) + '"]')?.focus({preventScroll: true});
            }
        } catch (error) {
            if (error.name !== "AbortError") { window.location.assign("/?" + params + "#dashboard-reports"); }
        } finally {
            if (activeRequest === request) { panel.removeAttribute("aria-busy"); }
        }
    }

    document.addEventListener("toggle", (event) => {
        if (event.target.id === "dashboard-reports" && event.target.open) { revealSelected(event.target); }
    }, true);

    document.addEventListener("submit", (event) => {
        if (!event.target.matches("[data-report-form]")) { return; }
        event.preventDefault();
        refresh(event.target);
    });
    document.addEventListener("change", (event) => {
        if (event.target.id === "report-view") { refresh(event.target.form); }
    });
    document.addEventListener("click", (event) => {
        const bar = event.target.closest("[data-report-period]");
        if (!bar) { return; }
        const form = bar.closest("#dashboard-reports").querySelector("[data-report-form]");
        const selected = form.elements.period;
        const compare = form.elements.compare;
        if (compare.value === bar.dataset.reportPeriod && compare.value !== selected.value) {
            compare.value = selected.value;
        }
        selected.value = bar.dataset.reportPeriod;
        refresh(form);
    });
})();

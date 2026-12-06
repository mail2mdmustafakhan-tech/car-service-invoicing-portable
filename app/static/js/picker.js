(function () {
    "use strict";

    var DEBOUNCE_MS = 180;

    function optionFor(item) {
        var option = document.createElement("option");
        option.value = String(item.id);
        option.textContent = item.label;
        if (item.no_vat) {
            option.setAttribute("data-no-vat", "1");
        }
        if (item.alert_level) {
            option.setAttribute("data-alert-level", item.alert_level);
            option.setAttribute("data-alert-label", item.alert_label || "");
            option.setAttribute("data-alert-note", item.alert_note || "");
            option.setAttribute("data-alert-when", item.alert_when || "");
        }
        return option;
    }

    function setUp(search) {
        var select = document.getElementById(search.dataset.pickerSearch);
        var matches = document.getElementById(search.dataset.pickerSearch + "-matches");
        var status = document.getElementById(search.dataset.pickerSearch + "-status");
        if (!select || !matches || !status) { return; }

        // A shallow copy keeps the initial options, including their data attributes.
        var original = Array.prototype.slice.call(select.options);
        var blank = original[0];
        var timer;
        var requestId = 0;

        function restore() {
            var chosen = select.selectedOptions[0];
            select.textContent = "";
            original.forEach(function (option) { select.appendChild(option); });
            if (chosen && chosen.value && !original.some(function (option) {
                return option.value === chosen.value;
            })) {
                select.insertBefore(chosen, blank.nextSibling);
            }
            select.value = chosen ? chosen.value : "";
        }

        function reset() {
            ++requestId;
            window.clearTimeout(timer);
            search.value = "";
            matches.replaceChildren();
            matches.hidden = true;
            status.textContent = "";
            restore();
        }

        function show(items) {
            var selected = select.selectedOptions[0];
            var chosen = selected && selected.value ? selected : null;
            select.replaceChildren(blank);
            if (chosen) { select.appendChild(chosen); }

            var results = document.createDocumentFragment();
            items.forEach(function (item) {
                var value = String(item.id);
                if (!chosen || chosen.value !== value) { select.appendChild(optionFor(item)); }

                var row = document.createElement("li");
                var button = document.createElement("button");
                button.type = "button";
                button.dataset.pickerOption = value;
                button.textContent = item.label;
                row.appendChild(button);
                results.appendChild(row);
            });
            select.value = chosen ? chosen.value : "";
            matches.replaceChildren(results);
            matches.hidden = !items.length;
            status.textContent = items.length ? "" : status.dataset.empty;
        }

        function run() {
            var mine = ++requestId;
            var query = search.value.trim();
            if (!query) { reset(); return; }

            fetch("/api/customers?q=" + encodeURIComponent(query),
                  { headers: { "Accept": "application/json" } })
                .then(function (response) {
                    if (!response.ok) { throw new Error("Customer search failed"); }
                    return response.json();
                })
                .then(function (items) {
                    if (mine === requestId) { show(items); }
                })
                .catch(function () {
                    if (mine === requestId) {
                        restore();
                        status.textContent = status.dataset.unavailable;
                    }
                });
        }

        function schedule() {
            ++requestId;
            window.clearTimeout(timer);
            if (!search.value.trim()) { reset(); return; }
            matches.replaceChildren();
            matches.hidden = true;
            status.textContent = status.dataset.loading;
            timer = window.setTimeout(run, DEBOUNCE_MS);
        }

        search.addEventListener("input", function (event) {
            if (!event.isComposing) { schedule(); }
        });
        search.addEventListener("compositionend", schedule);
        search.addEventListener("keydown", function (event) {
            if (event.isComposing || event.keyCode === 229) { return; }
            var first = matches.querySelector("button");
            if (event.key === "ArrowDown" && first) {
                event.preventDefault();
                first.focus();
            } else if (event.key === "Enter") {
                event.preventDefault();
                if (first) { first.focus(); }
                else {
                    window.clearTimeout(timer);
                    run();
                }
            }
        });

        matches.addEventListener("click", function (event) {
            var button = event.target.closest("button[data-picker-option]");
            if (!button) { return; }
            select.value = button.dataset.pickerOption;
            select.focus({preventScroll: true});
            select.dispatchEvent(new Event("input", {bubbles: true}));
            select.dispatchEvent(new Event("change", {bubbles: true}));
        });
        select.addEventListener("change", reset);
    }

    document.querySelectorAll("[data-picker-search]").forEach(setUp);
})();

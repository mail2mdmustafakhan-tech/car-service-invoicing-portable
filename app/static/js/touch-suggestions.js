(function () {
    "use strict";

    if (!window.matchMedia("(any-pointer: coarse)").matches) { return; }

    var label = document.currentScript.dataset.label;
    var menus = new WeakMap();
    var active;

    function close() {
        if (!active) { return; }
        active.menu.hidden = true;
        active = undefined;
    }

    function render(field) {
        var item = menus.get(field);
        var source = item ? item.source : field.list;
        if (!source || !source.options.length) { return; }
        if (active && active.field !== field) { close(); }

        if (!item) {
            var menu = document.createElement("ul");
            menu.className = "picker-matches";
            menu.setAttribute("aria-label", label);
            field.insertAdjacentElement("afterend", menu);
            field.removeAttribute("list");
            item = {field: field, source: source, menu: menu};
            menus.set(field, item);
        }

        var query = field.value.trim().toLowerCase();
        var results = document.createDocumentFragment();
        var seen = new Set();
        for (var option of source.options) {
            if (seen.size >= 8) { break; }
            if (!option.value || seen.has(option.value) ||
                (!option.value.toLowerCase().includes(query) && !option.label.toLowerCase().includes(query))) { continue; }
            seen.add(option.value);
            var row = document.createElement("li");
            var button = document.createElement("button");
            button.type = "button";
            button.value = option.value;
            button.textContent = option.label || option.value;
            row.appendChild(button);
            results.appendChild(row);
        }
        active = item;
        item.menu.replaceChildren(results);
        item.menu.hidden = !seen.size;
    }

    document.addEventListener("focusin", function (event) {
        if (active && active.menu.contains(event.target)) { return; }
        close();
        if (event.target instanceof HTMLInputElement) { render(event.target); }
    });
    document.addEventListener("input", function (event) {
        if (!event.isComposing && event.target instanceof HTMLInputElement &&
            (event.target.list || menus.has(event.target))) { render(event.target); }
    });
    document.addEventListener("compositionend", function (event) {
        if (event.target instanceof HTMLInputElement) { render(event.target); }
    });
    document.addEventListener("pointerdown", function (event) {
        if (active && event.target !== active.field && !active.menu.contains(event.target)) { close(); }
    });
    document.addEventListener("click", function (event) {
        if (!active || !active.menu.contains(event.target)) { return; }
        var button = event.target.closest("button");
        if (!button) { return; }
        var field = active.field;
        if (event.detail === 0) { field.focus({preventScroll: true}); }
        field.value = button.value;
        field.dispatchEvent(new Event("input", {bubbles: true}));
        field.dispatchEvent(new Event("change", {bubbles: true}));
        close();
    });
    document.addEventListener("keydown", function (event) {
        if (!active || active.menu.hidden) { return; }
        if (event.key === "ArrowDown" && event.target === active.field) {
            event.preventDefault();
            active.menu.querySelector("button").focus();
        } else if (event.key === "Escape") {
            event.preventDefault();
            var field = active.field;
            field.focus({preventScroll: true});
            close();
        }
    });
})();

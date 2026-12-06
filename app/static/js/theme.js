(function () {
    "use strict";

    var KEY = "cs-theme";
    var root = document.documentElement;
    var button = document.getElementById("themetoggle");
    if (!button) { return; }

    function current() {
        return root.getAttribute("data-theme") === "light" ? "light" : "dark";
    }

    function apply(theme) {
        root.setAttribute("data-theme", theme);
        button.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
    }

    apply(current());
    button.addEventListener("click", function () {
        var theme = current() === "dark" ? "light" : "dark";
        apply(theme);
        try {
            localStorage.setItem(KEY, theme);
        } catch (error) {
            // The theme still applies when storage is unavailable.
        }
    });
})();

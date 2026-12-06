/* ==========================================================================
   Shared number handling for the editors
   ==========================================================================

   The browser mirror of app/money.py. Both editors (invoice and repair
   contract) show running totals as the user types, and those previews have to
   agree exactly with what the server will store -- so the arithmetic here
   follows the same rules: integer minor units, integer thousandths for
   quantity, and halves rounding up.

   Attached to the page as a plain global rather than a module, so it works by
   opening the file with no bundler, no imports and no build step.
   ========================================================================== */

window.CSMoney = (function () {
    "use strict";

    var MINOR = 100;    // halalas per riyal
    var MILLI = 1000;   // thousandths per whole unit

    /* Reads what a person actually typed: thousands separators, a currency
       symbol, Arabic-Indic digits, or an Arabic decimal mark. */
    function parseNumber(text) {
        if (text === null || text === undefined) { return 0; }
        var cleaned = String(text)
            .replace(/[٠-٩]/g, function (d) {       // ٠١٢٣٤٥٦٧٨٩
                return String(d.charCodeAt(0) - 0x0660);
            })
            .replace(/[۰-۹]/g, function (d) {       // ۰۱۲۳۴۵۶۷۸۹
                return String(d.charCodeAt(0) - 0x06F0);
            })
            .replace(/٫/g, ".")                          // Arabic decimal mark
            .replace(/[,٬\s]/g, "")                      // separators
            .replace(/(SAR|ر\.س|﷼)/gi, "")
            .trim();
        var value = parseFloat(cleaned);
        return isFinite(value) ? value : 0;
    }

    /* Math.round takes halves upward for positive numbers, matching
       ROUND_HALF_UP on the server. Every amount here is positive. */
    function toMinor(text) { return Math.round(parseNumber(text) * MINOR); }
    function toMilli(text) { return Math.round(parseNumber(text) * MILLI); }

    function formatMinor(minor) {
        var sign = minor < 0 ? "-" : "";
        var abs = Math.abs(minor);
        var whole = Math.floor(abs / MINOR);
        var cents = abs % MINOR;
        return sign + whole.toLocaleString("en-US") + "." +
               (cents < 10 ? "0" + cents : String(cents));
    }

    /* qty x price, rounded to the nearest halala -- invoicing.line_total(). */
    function lineTotal(qtyMilli, priceMinor) {
        return Math.round((qtyMilli * priceMinor) / MILLI);
    }

    /* Fills a vehicle <select> with the chosen customer's cars, and copies
       that car's last odometer reading across when the field is still empty.
       Used by every editor that names a car.

       This used to work the other way round: the page carried every vehicle
       in the database as a hidden <option> and this function un-hid the ones
       belonging to the chosen customer. That is 6,000 options on the real
       register -- most of a megabyte, on every form, to show the two cars one
       customer owns. Now the server sends only the cars that are already
       chosen and the rest are fetched when the customer changes.

       The behaviour is deliberately unchanged, including the part that saves
       a click on nearly every job: when the customer owns exactly one car it
       is selected for them. */
    function linkCustomerToVehicle(customerSelect, vehicleSelect, odometerInput) {
        if (!customerSelect || !vehicleSelect) { return function () {}; }

        var blank = vehicleSelect.options[0];
        var inFlight = 0;

        function copyOdometer() {
            if (!odometerInput || odometerInput.value) { return; }
            var option = vehicleSelect.selectedOptions[0];
            if (option) {
                var last = option.getAttribute("data-odometer");
                if (last) { odometerInput.value = last; }
            }
        }

        function fill(cars, keep) {
            vehicleSelect.textContent = "";
            if (blank) { vehicleSelect.appendChild(blank); }

            cars.forEach(function (car) {
                var option = document.createElement("option");
                option.value = String(car.id);
                option.textContent = car.label;
                if (car.odometer) {
                    option.setAttribute("data-odometer", String(car.odometer));
                }
                vehicleSelect.appendChild(option);
            });

            var wanted = keep && cars.some(function (c) {
                return String(c.id) === String(keep);
            }) ? keep : "";
            // One car is the common case at a service centre, so pick it and
            // save a click on every job.
            if (!wanted && cars.length === 1) { wanted = String(cars[0].id); }
            vehicleSelect.value = wanted;
            copyOdometer();
        }

        function load(keepSelection) {
            var customerId = customerSelect.value;
            var keep = keepSelection ? vehicleSelect.value : "";

            var mine = ++inFlight;
            if (!keepSelection || !customerId) { fill([], ""); }
            vehicleSelect.disabled = Boolean(customerId) && !keepSelection;
            if (!customerId) {
                vehicleSelect.removeAttribute("aria-busy");
                return;
            }
            vehicleSelect.setAttribute("aria-busy", "true");

            fetch("/api/customers/" + encodeURIComponent(customerId) + "/vehicles",
                  { headers: { "Accept": "application/json" } })
                .then(function (response) {
                    if (!response.ok) { throw new Error("Vehicle lookup failed"); }
                    return response.json();
                })
                .then(function (cars) {
                    if (mine === inFlight) { fill(cars, keep); }
                })
                .catch(function () {
                    // The placeholder is safe if the current customer's lookup fails.
                })
                .finally(function () {
                    if (mine === inFlight) {
                        vehicleSelect.disabled = false;
                        vehicleSelect.removeAttribute("aria-busy");
                    }
                });
        }

        customerSelect.addEventListener("change", function () { load(false); });
        vehicleSelect.addEventListener("change", copyOdometer);

        /* On arrival the server has already rendered the right cars, if any:
           on an edit form that includes the one on the invoice. Fetching here
           as well would be a second request for a list we already have, and
           would briefly blank a field somebody can already see. */
        return load;
    }

    /* Reads the catalogue embedded in the page by the template. */
    function readCatalog() {
        var node = document.getElementById("catalog-data");
        if (!node) { return {}; }
        var byId = {};
        try {
            JSON.parse(node.textContent).forEach(function (item) {
                byId[String(item.id)] = item;
            });
        } catch (err) { /* a malformed block just means no picker help */ }
        return byId;
    }

    /* The same catalogue, indexed by what the user would type.

       A line has one field now: type a description, or pick a catalogue
       entry from the list the browser offers. Both land in the same box, so
       recognising a catalogue item means matching on its name rather than
       on a chosen id. Both languages are indexed, because someone working
       in Arabic may still type the English name and should get the price.

       Matching is case-insensitive and ignores surrounding space -- a
       trailing space from a double-click should not turn a cataloged
       service into an unpriced custom one. Anything that does not match is
       a custom description, which is a normal thing to want, not an error. */
    /* Four ways to name an item, all landing on the same entry: its code
       ("0123"), the code and name together as the dropdown offers them
       ("0123 \u2014 Oil Service With Filter"), the English name, or the
       Arabic one.

       Codes are indexed last and win, because a code is unique and a name
       need not be: his list has two entries called "Car Wash" under
       different codes, and the one somebody typed a code for is the one
       they meant. */
    function readCatalogByName() {
        var node = document.getElementById("catalog-data");
        if (!node) { return {}; }
        var byName = {};
        function put(key, item) {
            if (key) { byName[String(key).trim().toLowerCase()] = item; }
        }
        try {
            JSON.parse(node.textContent).forEach(function (item) {
                put(item.name_en, item);
                put(item.name_ar, item);
                if (item.code) {
                    put(item.code + " \u2014 " + item.name_en, item);
                    put(item.code + " \u2014 " + item.name_ar, item);
                    put(item.code, item);
                }
            });
        } catch (err) { /* a malformed block just means no suggestions */ }
        return byName;
    }

    /* Fill a line from the catalogue when its description names an entry.

       `fields` maps the parts of a row onto elements, so invoices, estimates
       and contracts can share this without pretending their rows are the
       same shape. Returns true when a catalogue item was recognised. */
    function applyCatalogByName(byName, fields) {
        var typed = (fields.description.value || "").trim().toLowerCase();
        var item = byName[typed];

        if (!item) {
            if (fields.catalogId) { fields.catalogId.value = ""; }
            return false;
        }

        if (fields.catalogId) { fields.catalogId.value = item.id; }
        if (fields.descriptionAr) { fields.descriptionAr.value = item.name_ar || ""; }
        /* A code is a reference, not a description. If what is in the box
           is a code, or the code-and-name the dropdown offers, put the
           item's own wording there instead -- that is what prints on the
           customer's invoice. A name typed by hand is left exactly as
           typed, capitals and all: linking the item is not a licence to
           rewrite what somebody chose to write. */
        var rtl = document.documentElement.lang === "ar";
        var name = rtl && item.name_ar ? item.name_ar : item.name_en;
        if (name && typed !== String(item.name_en || "").trim().toLowerCase()
                 && typed !== String(item.name_ar || "").trim().toLowerCase()) {
            fields.description.value = name;
        }
        if (fields.kind) { fields.kind.value = item.kind || "service"; }

        /* A price the user typed is theirs, and must survive. A price this
           function put there is ours, and must follow the description when it
           changes to another catalogue entry.

           The two are told apart by remembering what we last wrote on the
           row: if the box still holds exactly that, nobody has touched it.
           Without this, either a deliberate discount gets silently undone, or
           correcting a mis-picked line leaves the wrong price behind -- and
           the second is worse, because it reaches the customer looking
           entirely plausible. */
        if (fields.price) {
            var ours = fields.price.dataset.catalogPrice;
            var current = fields.price.value.trim();
            if (!current || current === ours) {
                fields.price.value = item.price;
                fields.price.dataset.catalogPrice = item.price;
            }
        }
        if (fields.unit && item.unit) { fields.unit.value = item.unit; }

        return true;
    }

    return {
        MINOR: MINOR,
        MILLI: MILLI,
        parseNumber: parseNumber,
        toMinor: toMinor,
        toMilli: toMilli,
        formatMinor: formatMinor,
        lineTotal: lineTotal,
        linkCustomerToVehicle: linkCustomerToVehicle,
        readCatalog: readCatalog,
        readCatalogByName: readCatalogByName,
        applyCatalogByName: applyCatalogByName,
        lang: function () {
            return document.documentElement.lang === "ar" ? "ar" : "en";
        }
    };
})();

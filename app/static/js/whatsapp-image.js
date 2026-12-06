(function () {
    "use strict";

    const field = document.getElementById("wa_image");
    const preview = document.getElementById("wa_image_preview");
    let previewUrl;

    field.addEventListener("change", () => {
        if (previewUrl) { URL.revokeObjectURL(previewUrl); }
        preview.removeAttribute("src");
        preview.hidden = true;
        const file = field.files[0];
        if (!file || !["image/jpeg", "image/png", "image/webp"].includes(file.type)) { return; }

        previewUrl = URL.createObjectURL(file);
        preview.src = previewUrl;
    });

    preview.addEventListener("load", () => { preview.hidden = false; });
    preview.addEventListener("error", () => { preview.hidden = true; });
})();

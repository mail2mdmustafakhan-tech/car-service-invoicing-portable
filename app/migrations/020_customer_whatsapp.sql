ALTER TABLE settings ADD COLUMN whatsapp_reminder_days INTEGER NOT NULL DEFAULT 180
    CHECK (whatsapp_reminder_days BETWEEN 1 AND 3650);
ALTER TABLE settings ADD COLUMN whatsapp_reminder_en TEXT NOT NULL DEFAULT '';
ALTER TABLE settings ADD COLUMN whatsapp_offer_en TEXT NOT NULL DEFAULT '';
ALTER TABLE settings ADD COLUMN whatsapp_greeting_en TEXT NOT NULL DEFAULT '';
ALTER TABLE settings ADD COLUMN whatsapp_reminder_ar TEXT NOT NULL DEFAULT '';
ALTER TABLE settings ADD COLUMN whatsapp_offer_ar TEXT NOT NULL DEFAULT '';
ALTER TABLE settings ADD COLUMN whatsapp_greeting_ar TEXT NOT NULL DEFAULT '';

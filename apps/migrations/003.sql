-- Default existing installations to CPU inference only if no device is already configured.
UPDATE settings SET config = config || '{"device":"cpu"}' WHERE NOT config ? 'device';

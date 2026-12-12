// frontend/src/api/backend.js

const BACKEND_URL = "http://127.0.0.1:8000";

async function safeJson(res) {
    const text = await res.text();
    try {
        return JSON.parse(text);
    } catch {
        return { raw: text };
    }
}

export async function getKbStatus() {
    const res = await fetch(`${BACKEND_URL}/kb/status`);
    return safeJson(res);
}

export async function getKbFiles() {
    const res = await fetch(`${BACKEND_URL}/kb/files`);
    return safeJson(res);
}

export async function getKbSources() {
    const res = await fetch(`${BACKEND_URL}/kb/sources`);
    return safeJson(res);
}

export async function uploadKbFile(file) {
    const form = new FormData();
    form.append("file", file);

    const res = await fetch(`${BACKEND_URL}/kb/upload`, {
        method: "POST",
        body: form
    });

    return safeJson(res);
}

export async function deleteKbSource(source) {
    const res = await fetch(`${BACKEND_URL}/kb/delete-source`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source })
    });

    return safeJson(res);
}

export async function kbReindex() {
    const res = await fetch(`${BACKEND_URL}/kb/reindex`, { method: "POST" });
    return safeJson(res);
}

export async function kbReset() {
    const res = await fetch(`${BACKEND_URL}/kb/reset`, { method: "POST" });
    return safeJson(res);
}

export { BACKEND_URL };
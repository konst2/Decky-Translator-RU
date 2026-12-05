// src/openai/OpenAiSettingsModal.tsx - address, model and key of the
// OpenAI-compatible method.
//
// The fields are free-form on purpose: the user may point the plugin at a
// cloud service (DeepSeek, OpenRouter, Groq) or at a server on their own PC
// (Ollama, LM Studio). Presets would go stale faster than model names.
//
// Values sent from a phone arrive here but are saved only after "Сохранить":
// the page itself does not apply them (see DEFER_SAVE_METHODS in
// key_entry_server.py), so an address changed by someone on the same network
// while the dialog is open cannot take effect unnoticed.

import { ModalRoot, DialogButton, TextField, Focusable } from "@decky/ui";
import { ReactNode, VFC, useRef, useState } from "react";
import {
    KeyEntryMethod,
    RemoteKeyEntry,
    ReceivedValues,
    takeReceivedValues,
} from "../tabs/RemoteKeyEntry";

export type OpenAiSettings = {
    baseUrl: string;
    model: string;
    apiKey: string;
};

const FieldHint: VFC<{ children: ReactNode }> = ({ children }) => (
    <div style={{ color: "#8b929a", fontSize: "12px", lineHeight: 1.35, marginTop: "4px" }}>
        {children}
    </div>
);

export const OpenAiSettingsModal: VFC<{
    current: OpenAiSettings;
    onSave: (values: OpenAiSettings) => Promise<boolean>;
    keyEntryMethod?: KeyEntryMethod;
    closeModal?: () => void;
}> = ({ current, onSave, keyEntryMethod = "openai", closeModal }) => {
    const [baseUrl, setBaseUrlState] = useState(current.baseUrl);
    const [model, setModelState] = useState(current.model);
    const [apiKey, setApiKeyState] = useState(current.apiKey);
    const [receivedNote, setReceivedNote] = useState("");
    const [error, setError] = useState("");
    const [saving, setSaving] = useState(false);

    // Same reason as in ApiKeyModal: a value from the phone may arrive
    // between renders, and the Save button must use the latest text.
    const baseUrlRef = useRef(baseUrl);
    const modelRef = useRef(model);
    const apiKeyRef = useRef(apiKey);
    const setBaseUrl = (value: string) => {
        baseUrlRef.current = value;
        setBaseUrlState(value);
    };
    const setModel = (value: string) => {
        modelRef.current = value;
        setModelState(value);
    };
    const setApiKey = (value: string) => {
        apiKeyRef.current = value;
        setApiKeyState(value);
    };

    // Filled in, not saved: the person checks them and presses "Сохранить".
    const handleReceived = (values: ReceivedValues) => {
        const fields: string[] = [];
        if (values.baseUrl !== undefined) {
            setBaseUrl(values.baseUrl);
            fields.push("адрес");
        }
        if (values.model !== undefined) {
            setModel(values.model);
            fields.push("модель");
        }
        if (values.key !== undefined) {
            setApiKey(values.key);
            fields.push("ключ");
        }
        setReceivedNote(
            `Получено с телефона: ${fields.join(", ")}. Проверьте и нажмите «Сохранить».`
        );
    };

    const save = async () => {
        if (saving) return;
        setError("");
        // Values posted just before the click may not have been polled yet.
        let received: ReceivedValues = {};
        try {
            received = await takeReceivedValues(keyEntryMethod);
        } catch {
            // Backend unreachable: save what is in the fields.
        }
        const next: OpenAiSettings = {
            baseUrl: (received.baseUrl ?? baseUrlRef.current).trim(),
            model: (received.model ?? modelRef.current).trim(),
            apiKey: (received.key ?? apiKeyRef.current).trim(),
        };

        if (next.baseUrl && !/^https?:\/\//i.test(next.baseUrl)) {
            setError("Адрес должен начинаться с http:// или https://");
            return;
        }

        setSaving(true);
        try {
            const saved = await onSave(next);
            if (saved) {
                closeModal?.();
            } else {
                setError("Не удалось сохранить настройки");
            }
        } finally {
            setSaving(false);
        }
    };

    return (
        <ModalRoot onCancel={closeModal} onEscKeypress={closeModal}>
            <div style={{ padding: "20px", minWidth: "440px" }}>
                <h2 style={{ marginBottom: "15px" }}>OpenAI-совместимый сервер</h2>
                <p style={{ marginBottom: "15px", color: "#aaa", fontSize: "13px" }}>
                    Подойдёт любой сервис с API OpenAI: DeepSeek, OpenRouter, Groq.
                    Или сервер на своём ПК: Ollama, LM Studio.
                </p>
                <TextField
                    label="Адрес сервера"
                    value={baseUrl}
                    bShowClearAction={true}
                    onChange={(e) => setBaseUrl(e.target.value)}
                />
                <FieldHint>
                    Например: https://api.deepseek.com/v1 или http://192.168.1.10:11434/v1.
                    Адрес — до /v1, часть /chat/completions плагин добавит сам.
                    Для сервера на своём ПК — адрес ПК, не localhost.
                </FieldHint>
                <div style={{ marginTop: "12px" }}>
                    <TextField
                        label="Название модели"
                        value={model}
                        bShowClearAction={true}
                        onChange={(e) => setModel(e.target.value)}
                    />
                    <FieldHint>
                        Например: deepseek-flash, qwen2.5:7b.
                        Для Ollama список моделей — «ollama list».
                    </FieldHint>
                </div>
                <div style={{ marginTop: "12px" }}>
                    <TextField
                        label="API-ключ"
                        value={apiKey}
                        bIsPassword={true}
                        bShowClearAction={true}
                        onChange={(e) => setApiKey(e.target.value)}
                    />
                    <FieldHint>
                        Из личного кабинета сервиса. Для Ollama и LM Studio не нужен —
                        оставьте пустым.
                    </FieldHint>
                </div>
                {receivedNote && (
                    <div style={{ color: "#4caf50", fontSize: "13px", marginTop: "10px" }}>
                        {receivedNote}
                    </div>
                )}
                {error && (
                    <div style={{ color: "#ff6b6b", fontSize: "13px", marginTop: "10px" }}>
                        {error}
                    </div>
                )}
                <RemoteKeyEntry method={keyEntryMethod} onReceived={handleReceived} />
                <Focusable
                    style={{ display: "flex", gap: "10px", marginTop: "20px", justifyContent: "flex-end" }}
                >
                    <DialogButton onClick={closeModal}>Отмена</DialogButton>
                    <DialogButton onClick={save}>Сохранить</DialogButton>
                </Focusable>
            </div>
        </ModalRoot>
    );
};

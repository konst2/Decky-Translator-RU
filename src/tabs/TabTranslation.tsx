// src/tabs/TabTranslation.tsx - Language and provider settings

import {
    PanelSection,
    PanelSectionRow,
    Dropdown,
    DropdownItem,
    DropdownOption,
    SliderField,
    ToggleField,
    ButtonItem,
    showModal,
    ModalRoot,
    ConfirmModal,
    DialogButton,
    Field,
    Focusable
} from "@decky/ui";

import { VFC, ReactNode, useState, useEffect, useRef, useCallback, RefObject } from "react";
import { call, toaster } from "@decky/api";
import { useSettings } from "../SettingsContext";
import { BottomSpacer } from "./BottomSpacer";
import { ApiKeyModal } from "./ApiKeyModal";
import { OpenAiSettingsModal } from "../openai/OpenAiSettingsModal";
import { openGlossaryModal } from "../glossary/GlossaryModal";
import { DataFlowBadge, OCR_DATA_FLOW, TRANSLATION_DATA_FLOW } from "./DataFlowBadge";
import { HiKey, HiEnvelope, HiLockClosed, HiInboxArrowDown, HiTrash, HiXMark, HiXCircle, HiExclamationTriangle, HiInformationCircle } from "react-icons/hi2";
import { BsArrowRepeat, BsStars } from "react-icons/bs";

// @ts-ignore
import ocrspaceLogo from "../../assets/ocrspace-logo.png";
// @ts-ignore
import googlecloudLogo from "../../assets/googlecloud-logo.png";
// @ts-ignore
import googletranslateLogo from "../../assets/googletranslate-logo.png";
// @ts-ignore
import geminiLogo from "../../assets/gemini-logo.png";
// @ts-ignore
import yandexTranslateLogo from "../../assets/yandex-translate-logo.png";
// @ts-ignore
import mymemoryLogo from "../../assets/mymemory-logo.png";
// @ts-ignore
import gigachatLogo from "../../assets/gigachat-logo.png";
// @ts-ignore
import openaiLogo from "../../assets/openai-logo.png";
// @ts-ignore
import steamdeckLogo from "../../assets/steamdeck-logo.png";
// @ts-ignore
import chromeLogo from "../../assets/chrome-logo.png";
import { SETTINGS_DEFAULTS } from "../settingsDefaults";

// Language options with flag emojis
const languageOptions = [
    { label: "\ud83c\udf10 Автоопределение", data: "auto" },
    { label: "\ud83c\uddf8\ud83c\udde6 Арабский", data: "ar" },
    { label: "\ud83c\udde7\ud83c\uddec Болгарский", data: "bg" },
    { label: "\ud83c\udde8\ud83c\uddf3 Китайский (упрощённый)", data: "zh-CN" },
    { label: "\ud83c\uddf9\ud83c\uddfc Китайский (традиционный)", data: "zh-TW" },
    { label: "\ud83c\udded\ud83c\uddf7 Хорватский", data: "hr" },
    { label: "\ud83c\udde8\ud83c\uddff Чешский", data: "cs" },
    { label: "\ud83c\udde9\ud83c\uddf0 Датский", data: "da" },
    { label: "\ud83c\uddf3\ud83c\uddf1 Нидерландский", data: "nl" },
    { label: "\ud83c\uddec\ud83c\udde7 Английский", data: "en" },
    { label: "\ud83c\uddeb\ud83c\uddee Финский", data: "fi" },
    { label: "\ud83c\uddeb\ud83c\uddf7 Французский", data: "fr" },
    { label: "\ud83c\udde9\ud83c\uddea Немецкий", data: "de" },
    { label: "\ud83c\uddec\ud83c\uddf7 Греческий", data: "el" },
    { label: "\ud83c\uddee\ud83c\uddf3 Хинди", data: "hi" },
    { label: "\ud83c\udded\ud83c\uddfa Венгерский", data: "hu" },
    { label: "\ud83c\uddee\ud83c\uddf9 Итальянский", data: "it" },
    { label: "\ud83c\uddef\ud83c\uddf5 Японский", data: "ja" },
    { label: "\ud83c\uddf0\ud83c\uddf7 Корейский", data: "ko" },
    { label: "\ud83c\uddf3\ud83c\uddf4 Норвежский", data: "no" },
    { label: "\ud83c\uddf5\ud83c\uddf1 Польский", data: "pl" },
    { label: "\ud83c\uddf5\ud83c\uddf9 Португальский", data: "pt" },
    { label: "\ud83c\uddf7\ud83c\uddf4 Румынский", data: "ro" },
    { label: "\ud83c\uddf7\ud83c\uddfa Русский", data: "ru" },
    { label: "\ud83c\uddea\ud83c\uddf8 Испанский", data: "es" },
    { label: "\ud83c\uddf8\ud83c\uddea Шведский", data: "sv" },
    { label: "\ud83c\uddf9\ud83c\udded Тайский", data: "th" },
    { label: "\ud83c\uddf9\ud83c\uddf7 Турецкий", data: "tr" },
    { label: "\ud83c\uddfa\ud83c\udde6 Украинский", data: "uk" },
    { label: "\ud83c\uddfb\ud83c\uddf3 Вьетнамский", data: "vi" }
];

const selectLanguageOption = { label: "Выберите язык...", data: "" };
const outputLanguageOptions = languageOptions.filter(lang => lang.data !== "auto");

// Languages RapidOCR able to work with
const rapidocrLanguages = new Set([
    'en', 'zh-CN', 'zh-TW', 'ja', 'ko',
    'de', 'fr', 'es', 'it', 'pt', 'nl', 'no', 'pl', 'tr', 'ro', 'vi', 'fi', 'hr',
    'cs', 'hu', 'sv', 'da',
    'ru', 'uk', 'el', 'th', 'bg'
]);

function formatBytes(bytes: number): string {
    if (bytes < 1024) return bytes + ' Б';
    if (bytes < 1024 * 1024) return Math.round(bytes / 1024) + ' КБ';
    return Math.round(bytes / (1024 * 1024)) + ' МБ';
}

const cacheProviderLabel = (p: string) => ({
    ct2: "Локально",
    opusmt: "Локально (лёгкая)",
    freegoogle: "Google Translate",
    mymemory: "MyMemory",
    googlecloud: "Google Cloud",
    yandex: "Яндекс",
    gigachat: "GigaChat",
    gigachat_plus: "GigaChat+",
    openai_compatible: "OpenAI-совместимый",
    openai_plus: "OpenAI+",
    gemini_vision: "Gemini Vision",
} as Record<string, string>)[p] || p || "?";

const cacheLangFlag = (code: string) => {
    const opt = languageOptions.find(o => o.data === code);
    return opt ? opt.label.split(" ")[0] : code;
};

// compare by word content only, ignoring spacing, punctuation and case
const cacheWordContent = (s: string) => (s || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
const cacheSameText = (a: string, b: string) => cacheWordContent(a) === cacheWordContent(b);

// matches the backend MAX_ROWS eviction cap, so we load every cached entry
const CACHE_ENTRY_LIMIT = 50000;
const CACHE_PAGE_SIZE = 100;

const CacheEntriesModal: VFC<{ closeModal?: () => void; onCleared?: () => void }> = ({ closeModal, onCleared }) => {
    const [entries, setEntries] = useState<any[] | null>(null);
    const [filter, setFilter] = useState<"all" | "unique" | "identical">("all");
    const [page, setPage] = useState(0);
    const [confirmClear, setConfirmClear] = useState(false);
    const wrapRef = useRef<HTMLDivElement>(null);
    const trackRef = useRef<HTMLDivElement>(null);
    const thumbRef = useRef<HTMLDivElement>(null);

    const cycleFilter = () => {
        const order = ["unique", "identical", "all"] as const;
        setFilter(f => order[(order.indexOf(f) + 1) % order.length]);
        setPage(0);
        setConfirmClear(false);
    };

    useEffect(() => {
        call<[number], any[]>('get_translation_cache_entries', CACHE_ENTRY_LIMIT)
            .then((rows) => setEntries(rows || []))
            .catch(() => setEntries([]));
    }, []);

    const all = entries || [];
    const shown = filter === "all"
        ? all
        : all.filter(e => cacheSameText(e.source, e.translation) === (filter === "identical"));
    const totalPages = Math.max(1, Math.ceil(shown.length / CACHE_PAGE_SIZE));
    const pageItems = shown.slice(page * CACHE_PAGE_SIZE, (page + 1) * CACHE_PAGE_SIZE);

    useEffect(() => {
        if (page >= totalPages) setPage(totalPages - 1);
    }, [totalPages, page]);

    useEffect(() => {
        const sc = wrapRef.current?.querySelector(".dt-cache-scroll") as HTMLElement | null;
        const track = trackRef.current;
        const thumbEl = thumbRef.current;
        if (!sc || !track || !thumbEl) return;
        const update = () => {
            const h = sc.clientHeight;
            if (!sc.scrollHeight || sc.scrollHeight <= h) {
                track.style.display = "none";
                return;
            }
            track.style.display = "block";
            const height = Math.max(24, h * h / sc.scrollHeight);
            const range = sc.scrollHeight - h;
            const top = range > 0 ? (sc.scrollTop / range) * (h - height) : 0;
            thumbEl.style.height = `${height}px`;
            thumbEl.style.transform = `translateY(${top}px)`;
        };
        update();
        sc.addEventListener("scroll", update);
        return () => sc.removeEventListener("scroll", update);
    }, [entries, filter, page]);

    const removeEntry = async (e: any) => {
        await call<[string, string, string], any>('delete_translation_cache_entry', e.sourceLang, e.targetLang, e.source);
        setEntries(prev => prev ? prev.filter(x => !(x.sourceLang === e.sourceLang && x.targetLang === e.targetLang && x.source === e.source)) : prev);
    };

    // first press arms the button, second press actually clears
    const handleClear = async () => {
        if (!confirmClear) {
            setConfirmClear(true);
            return;
        }
        setConfirmClear(false);
        await call<[], any>('clear_translation_cache');
        setEntries([]);
        onCleared?.();
    };

    const onThumbDown = (e: any) => {
        e.preventDefault();
        const sc = wrapRef.current?.querySelector(".dt-cache-scroll") as HTMLElement | null;
        if (!sc) return;
        const startY = e.clientY;
        const startScroll = sc.scrollTop;
        const track = sc.clientHeight;
        const thumbH = Math.max(24, track * track / sc.scrollHeight);
        const travel = track - thumbH;
        const scrollRange = sc.scrollHeight - track;
        const onMove = (ev: MouseEvent) => {
            if (travel > 0) sc.scrollTop = startScroll + (ev.clientY - startY) * (scrollRange / travel);
        };
        const onUp = () => {
            document.removeEventListener("mousemove", onMove);
            document.removeEventListener("mouseup", onUp);
        };
        document.addEventListener("mousemove", onMove);
        document.addEventListener("mouseup", onUp);
    };

    const pagerButton = (label: string, enabled: boolean, onClick: () => void) => {
        const base = { minWidth: "auto", width: "auto", padding: "4px 14px", fontSize: "12px" };
        return enabled
            ? <DialogButton onClick={onClick} style={base}>{label}</DialogButton>
            : <div style={{ ...base, opacity: 0.3, color: "#8b929a", display: "flex", alignItems: "center", justifyContent: "center", background: "rgba(255,255,255,0.05)", borderRadius: "2px" }}>{label}</div>;
    };

    return (
        <ModalRoot onCancel={closeModal} onEscKeypress={closeModal}>
            <Focusable
                style={{ display: "flex", flexDirection: "column", maxHeight: "70vh", boxSizing: "border-box", minWidth: "540px" }}
            >
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "10px", marginBottom: "10px", flexShrink: 0 }}>
                    <div style={{ fontSize: "16px", fontWeight: "bold" }}>{filter === "all" ? "Все" : filter === "unique" ? "Уникальные" : "Одинаковые"} переводы в кэше{entries !== null && <span style={{ color: "rgba(255,255,255,0.45)" }}> ({shown.length})</span>}</div>
                    {all.length > 0 && (
                        <Focusable style={{ display: "flex", gap: "8px", alignItems: "center", flex: "0 0 auto" }}>
                            <DialogButton
                                onClick={cycleFilter}
                                style={{ width: "auto", minWidth: "auto", height: "32px", padding: "0 12px", whiteSpace: "nowrap", display: "flex", alignItems: "center", justifyContent: "center", fontSize: "13px" }}
                            >
                                Показано: {filter === "all" ? "все" : `${filter === "unique" ? "уникальные" : "одинаковые"}`}
                            </DialogButton>
                            <DialogButton
                                onClick={handleClear}
                                style={{ width: "auto", minWidth: "auto", height: "32px", padding: "0 12px", whiteSpace: "nowrap", display: "flex", alignItems: "center", justifyContent: "center", gap: "6px", fontSize: "13px", color: confirmClear ? "#ff4d4d" : undefined }}
                            >
                                {confirmClear ? <HiExclamationTriangle style={{ fontSize: "16px" }} /> : <HiXCircle style={{ fontSize: "16px" }} />}
                                {confirmClear ? "Вы уверены?" : "Очистить всё"}
                            </DialogButton>
                        </Focusable>
                    )}
                </div>
                <style>{`.dt-rowfocus { background: rgba(103,160,255,0.22) !important; }`}</style>
                {entries === null && <p style={{ color: "#aaa" }}>Загрузка...</p>}
                {entries !== null && shown.length === 0 && (
                    <p style={{ color: "#aaa" }}>{all.length === 0 ? "В кэше пока пусто." : "Нечего показывать."}</p>
                )}
                {shown.length > 0 && (
                    <div ref={wrapRef} style={{ position: "relative", flex: "1 1 auto", minHeight: 0, display: "flex" }}>
                        <Focusable key={`${filter}-${page}`} className="dt-cache-scroll" style={{ flex: 1, overflowY: "scroll", display: "flex", flexDirection: "column", gap: "6px", paddingRight: "12px", paddingTop: "8px", paddingBottom: "8px" }}>
                            {pageItems.map((e) => (
                                <Focusable
                                    key={`${e.sourceLang}|${e.targetLang}|${e.source}`}
                                    focusWithinClassName="dt-rowfocus"
                                    style={{ display: "flex", gap: "10px", alignItems: "center", paddingRight: "10px", background: "rgba(255,255,255,0.04)", borderRadius: "4px", scrollMargin: "8px" }}
                                >
                                    <Focusable
                                        onActivate={() => {}}
                                        noFocusRing
                                        style={{ flex: "1 1 auto", minWidth: 0, display: "flex", flexDirection: "column", gap: "2px", padding: "8px 0 8px 10px", scrollMargin: "8px" }}
                                    >
                                        <div style={{ display: "flex", justifyContent: "space-between", gap: "8px", color: "rgba(255,255,255,0.28)", fontSize: "9px" }}>
                                            <span><span style={{ fontWeight: "bold" }}>Переведено с помощью:</span> {cacheProviderLabel(e.provider)}</span>
                                            <span><span style={{ fontWeight: "bold" }}>Дата:</span> {e.createdAt ? new Date(e.createdAt * 1000).toLocaleString([], { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : ""}</span>
                                            <span><span style={{ fontWeight: "bold" }}>Использовано:</span> {e.hits} {e.hits === 1 ? "раз" : "раз"}</span>
                                        </div>
                                        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                            <span style={{ fontSize: "14px", flexShrink: 0, width: "20px", textAlign: "center" }}>{cacheLangFlag(e.sourceLang)}</span>
                                            <span style={{ color: "#dcdedf", fontSize: "11px", flex: "1 1 auto", minWidth: 0 }}>{e.source}</span>
                                        </div>
                                        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                            <span style={{ fontSize: "14px", flexShrink: 0, width: "20px", textAlign: "center" }}>{cacheLangFlag(e.targetLang)}</span>
                                            <span style={{ color: "#6fcf97", fontStyle: "italic", fontSize: "11px", flex: "1 1 auto", minWidth: 0 }}>{e.translation}</span>
                                        </div>
                                    </Focusable>
                                    <DialogButton
                                        onClick={() => removeEntry(e)}
                                        style={{ minWidth: "32px", width: "32px", height: "32px", padding: "0", flexShrink: 0, display: "flex", alignItems: "center", justifyContent: "center" }}
                                    >
                                        <HiTrash />
                                    </DialogButton>
                                </Focusable>
                            ))}
                        </Focusable>
                        <div ref={trackRef} style={{ position: "absolute", top: 0, right: "2px", width: "8px", height: "100%", borderRadius: "4px", background: "rgba(255,255,255,0.08)", display: "none" }}>
                            <div ref={thumbRef} onMouseDown={onThumbDown} style={{ position: "absolute", left: 0, width: "100%", height: 0, background: "rgba(255,255,255,0.4)", borderRadius: "4px", cursor: "pointer" }} />
                        </div>
                    </div>
                )}
                {totalPages > 1 && (
                    <Focusable style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: "12px", marginTop: "8px", flexShrink: 0 }}>
                        {pagerButton("Назад", page > 0, () => setPage(p => Math.max(0, p - 1)))}
                        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", minWidth: "80px" }}>
                            <span style={{ fontSize: "12px", color: "#8b929a" }}>Страница {page + 1} / {totalPages}</span>
                            <span style={{ fontSize: "9px", color: "rgba(255,255,255,0.28)" }}>{pageItems.length} из {shown.length}</span>
                        </div>
                        {pagerButton("Вперёд", page < totalPages - 1, () => setPage(p => Math.min(totalPages - 1, p + 1)))}
                    </Focusable>
                )}
            </Focusable>
        </ModalRoot>
    );
};

const languageLabel = (code: string) =>
    languageOptions.find(option => option.data === code)?.label ?? code;

const knownGeminiModels: DropdownOption[] = [
    { label: <span>2.5 Flash</span>, data: "gemini-2.5-flash" },
    { label: <span>2.5 Flash Lite</span>, data: "gemini-2.5-flash-lite" },
    { label: <span>3 Flash (Preview)</span>, data: "gemini-3-flash-preview" },
    { label: <span>3 Flash</span>, data: "gemini-3-flash" },
    { label: <span>3.1 Flash Lite (Preview)</span>, data: "gemini-3.1-flash-lite-preview" },
    { label: <span>3.1 Flash Lite</span>, data: "gemini-3.1-flash-lite" },
];

const GeminiModelSelector: VFC<{
    selectedModel: string;
    hasApiKey: boolean;
    onChange: (model: string) => void;
}> = ({ selectedModel, hasApiKey, onChange }) => {
    const [models, setModels] = useState<DropdownOption[]>(knownGeminiModels);
    const [loading, setLoading] = useState(false);
    const [validated, setValidated] = useState(false);

    const validateModels = async () => {
        if (!hasApiKey) return;
        setLoading(true);
        try {
            const available = await call<[], string[]>('get_gemini_models');
            if (available && available.length > 0) {
                const availableSet = new Set(available);
                const filtered = knownGeminiModels.filter(m => availableSet.has(m.data));
                if (filtered.length > 0) {
                    setModels(filtered);
                    // If current selection was removed, switch to first available
                    if (!availableSet.has(selectedModel) && filtered.length > 0) {
                        onChange(filtered[0].data);
                    }
                }
            }
            setValidated(true);
        } catch (e) {
            // keep full list on error
        }
        setLoading(false);
    };

    // Validate when component mounts (user selected Gemini Vision)
    useEffect(() => {
        if (hasApiKey && !validated) {
            validateModels();
        }
    }, [hasApiKey]);

    return (
        <>
            <style>{`@keyframes gemini-spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>
            <PanelSectionRow>
                <Field
                    label="Модель Gemini"
                    childrenContainerWidth="max"
                    childrenLayout="below"
                    focusable={false}
                >
                    <Focusable style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                        <div style={{ flex: 1 }}>
                            <Dropdown
                                rgOptions={models}
                                selectedOption={selectedModel}
                                onChange={(option) => onChange(option.data)}
                            />
                        </div>
                        <DialogButton
                            onClick={validateModels}
                            disabled={loading || !hasApiKey}
                            style={{ minWidth: "40px", width: "40px", padding: "10px 0" }}
                        >
                            <BsArrowRepeat style={loading ? { animation: "gemini-spin 1s linear infinite" } : {}} />
                        </DialogButton>
                    </Focusable>
                </Field>
            </PanelSectionRow>
        </>
    );
};

type ModelDownloadState = {
    status: any;
    isDownloading: boolean;
    isDownloaded: boolean;
    progressPct: number;
    statusColor: string;
    statusText: string;
    ActionIcon: typeof HiInboxArrowDown;
    onActionClick: () => void;
};

function formatApproxSize(mb: number): string {
    if (mb >= 1000) {
        // Russian uses a decimal comma: "1,4 ГБ", not "1.4 ГБ".
        return `${(mb / 1024).toFixed(1).replace('.', ',')} ГБ`;
    }
    return `${Math.round(mb)} МБ`;
}

// «Чего-то не хватает»: модель не установлена (строка статуса) и значок
// в списке методов. Один цвет, чтобы значок читался как та же строка статуса.
// Тот же красный на вкладке и у «Необходимо добавить API-ключ».
const MISSING_COLOR = "#ff6b6b";

function useModelDownload(opts: {
    getStatusCall: string;
    downloadCall: string;
    cancelCall: string;
    deleteCall: string;
    clearErrorCall: string;
    defaultApproxMb: number;
    modelName: string; // shown in the delete confirmation
}): ModelDownloadState {
    const [status, setStatus] = useState<any>({
        downloaded: false, size: 0, approx_size_mb: opts.defaultApproxMb,
        downloading: false, progress: 0, error: null, supported: true,
    });
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

    const refresh = useCallback(async () => {
        try {
            const s = await call<[], any>(opts.getStatusCall);
            if (s) setStatus(s);
        } catch (e) { /* ignore */ }
    }, [opts.getStatusCall]);

    useEffect(() => { refresh(); }, []);

    useEffect(() => {
        if (status.downloading) {
            pollRef.current = setInterval(refresh, 500);
        } else if (pollRef.current) {
            clearInterval(pollRef.current);
            pollRef.current = null;
        }
        return () => {
            if (pollRef.current) clearInterval(pollRef.current);
        };
    }, [status.downloading, refresh]);

    const handleDownload = async () => {
        await call(opts.clearErrorCall);
        const started = await call<[], boolean>(opts.downloadCall);
        if (started) {
            setStatus((prev: any) => ({ ...prev, downloading: true, progress: 0, error: null }));
        }
    };
    const handleCancel = async () => { await call(opts.cancelCall); };
    // The same button downloads the model and, once it is downloaded, deletes
    // it. A second press right after the download used to wipe the model
    // (1.4 GB for NLLB) without a question, so deletion asks first.
    const handleDelete = () => {
        const sizeText = status.size
            ? formatBytes(status.size)
            : formatApproxSize(status.approx_size_mb || opts.defaultApproxMb);
        showModal(
            <ConfirmModal
                strTitle="Удалить модель?"
                strDescription={`${opts.modelName} (${sizeText}) будет удалена. Чтобы снова пользоваться этим методом, её придётся скачать заново.`}
                strOKButtonText="Удалить"
                strCancelButtonText="Отмена"
                bDestructiveWarning={true}
                onOK={async () => { await call(opts.deleteCall); refresh(); }}
            />
        );
    };

    const isDownloading = status.downloading;
    const isDownloaded = status.downloaded;
    const progressPct = Math.round((status.progress || 0) * 100);
    const statusColor = isDownloading ? "#ffa726" : isDownloaded ? "#4caf50" : MISSING_COLOR;
    const installedSize = status.size ? ` (${formatBytes(status.size)})` : '';
    const approxSize = status.approx_size_mb ? ` (${formatApproxSize(status.approx_size_mb)})` : '';
    const statusText = isDownloading
        ? `загрузка ${progressPct}%`
        : isDownloaded
            ? `Установлено${installedSize}`
            : `Не установлено${approxSize}`;
    const ActionIcon = isDownloading ? HiXMark : isDownloaded ? HiTrash : HiInboxArrowDown;
    const onActionClick = isDownloading ? handleCancel : isDownloaded ? handleDelete : handleDownload;

    return { status, isDownloading, isDownloaded, progressPct, statusColor, statusText, ActionIcon, onActionClick };
}

function useChromeScreenAIStatus() {
    return useModelDownload({
        getStatusCall: 'get_chromescreenai_status',
        downloadCall: 'download_chromescreenai',
        cancelCall: 'cancel_chromescreenai_download',
        deleteCall: 'delete_chromescreenai',
        clearErrorCall: 'clear_chromescreenai_error',
        defaultApproxMb: 120,
        modelName: 'Модель Chrome Screen AI',
    });
}

function useNllbModelStatus() {
    return useModelDownload({
        getStatusCall: 'get_nllb_model_status',
        downloadCall: 'download_nllb_model',
        cancelCall: 'cancel_nllb_download',
        deleteCall: 'delete_nllb_model',
        clearErrorCall: 'clear_nllb_model_error',
        defaultApproxMb: 1410,
        modelName: 'Модель перевода NLLB-200',
    });
}

function useOpusMtModelStatus() {
    return useModelDownload({
        getStatusCall: 'get_opusmt_model_status',
        downloadCall: 'download_opusmt_model',
        cancelCall: 'cancel_opusmt_download',
        deleteCall: 'delete_opusmt_model',
        clearErrorCall: 'clear_opusmt_model_error',
        defaultApproxMb: 82,
        modelName: 'Лёгкая модель Opus-MT en→ru',
    });
}

function useRapidOCRStatus() {
    return useModelDownload({
        getStatusCall: 'get_rapidocr_models_status',
        downloadCall: 'download_rapidocr_models',
        cancelCall: 'cancel_rapidocr_models_download',
        deleteCall: 'delete_rapidocr_models',
        clearErrorCall: 'clear_rapidocr_models_error',
        defaultApproxMb: 75,
        modelName: 'Модель RapidOCR',
    });
}

const ModelActionButton: VFC<{
    state: ModelDownloadState;
    actionRef?: RefObject<HTMLDivElement>;
}> = ({ state, actionRef }) => {
    const { ActionIcon, onActionClick, isDownloaded, isDownloading } = state;
    const needsDownload = !isDownloaded && !isDownloading;
    return (
        <>
            <style>{`@keyframes dt-download-pulse { 0%, 100% { box-shadow: 0 0 0 0 rgba(255, 255, 255, 0); } 50% { box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.45); } }`}</style>
            <DialogButton
                ref={actionRef}
                onClick={onActionClick}
                style={{
                    minWidth: "40px",
                    width: "40px",
                    padding: "10px 0",
                    animation: needsDownload ? "dt-download-pulse 1.6s ease-in-out infinite" : undefined,
                }}
            >
                <ActionIcon style={{ transform: "scale(1.25) translateY(1px)" }} />
            </DialogButton>
        </>
    );
};

const ModelStatusIndicator: VFC<{ state: ModelDownloadState }> = ({ state }) => (
    <div style={{
        display: "flex",
        alignItems: "center",
        gap: "6px",
        marginBottom: "6px",
        marginLeft: "26px",
        fontSize: "11px",
    }}>
        <div style={{
            width: "6px",
            height: "6px",
            borderRadius: "50%",
            backgroundColor: state.statusColor,
            flexShrink: 0,
        }} />
        <span style={{ color: state.statusColor }}>{state.statusText}</span>
    </div>
);

const ModelHeadingProgressBar: VFC<{ state: ModelDownloadState }> = ({ state }) => (
    state.isDownloading ? (
        <div style={{
            marginTop: "2px",
            marginBottom: "4px",
            marginLeft: "26px",
            height: "2px",
            backgroundColor: "rgba(255,255,255,0.1)",
            borderRadius: "2px",
            overflow: "hidden",
        }}>
            <div style={{
                width: `${state.progressPct}%`,
                height: "100%",
                backgroundColor: state.statusColor,
                borderRadius: "2px",
                transition: "width 0.3s ease",
            }} />
        </div>
    ) : null
);

const ModelDownloadError: VFC<{ state: ModelDownloadState }> = ({ state }) => (
    state.status.error && !state.isDownloading ? (
        <div style={{
            color: "#ff6b6b",
            fontSize: "11px",
            marginTop: "6px",
            marginBottom: "4px",
            whiteSpace: "normal",
            wordBreak: "break-word",
        }}>
            {state.status.error}
        </div>
    ) : null
);

const StarRating: VFC<{ label: string; filled: number; total?: number }> = ({ label, filled, total = 3 }) => (
    <span style={{ display: "flex", alignItems: "center", gap: "4px" }}>
        <span style={{ color: "#888", fontSize: "11px" }}>{label}</span>
        {Array.from({ length: total }, (_, i) => (
            <svg key={i} width="10" height="10" viewBox="0 0 24 24" fill={i < filled ? "#ffa726" : "#444"}>
                <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01z"/>
            </svg>
        ))}
    </span>
);

const ProviderRating: VFC<{ quality: number; speed: number }> = ({ quality, speed }) => (
    <div style={{ display: "flex", gap: "16px", marginBottom: "6px" }}>
        <StarRating label="Качество" filled={quality} />
        <StarRating label="Скорость" filled={speed} />
    </div>
);

// Same orange as the other warnings in provider descriptions: in this tab
// orange always means "something may not work", never "a plus".
const WARNING_COLOR = "#ffa726";
const HINT_COLOR = "#9aa0a6";

// Notes are hidden on the closed dropdown button (the long text does not fit
// there) by a <style> inside the dropdown wrapper. The opened list is rendered
// outside the wrapper, so the notes stay visible in it. The provider
// description below the dropdown repeats any warning.
const OPTION_NOTE_CLASS = "dt-option-note";
// Значок «нужна загрузка / нужен ключ» скрыт на закрытой кнопке так же:
// там он лишний — описание метода под списком говорит то же словами.
const OPTION_NEEDS_CLASS = "dt-option-needs";

/**
 * Чего методу не хватает, чтобы заработать: скачать модель или ввести ключ.
 * Значок в списке методов — тот же, что на кнопке, которую человек нажмёт
 * следующей (кнопка загрузки модели, кнопка ключа рядом со списком), поэтому
 * понятен без подписи. Полный текст — в описании метода под списком.
 * Место справа в пункте списка (note) занято рекомендациями и «может не
 * работать из РФ», поэтому значок, а не текст.
 */
type ProviderNeeds = "download" | "key";

const ProviderNeedsIcon: VFC<{ needs: ProviderNeeds }> = ({ needs }) => {
    const Icon = needs === "download" ? HiInboxArrowDown : HiKey;
    // Цвет «не хватает» — как у «Не установлено» под списком. Серый (как у
    // замка) терялся: значок стоит только у метода, которому чего-то не хватает,
    // и должен быть заметен. Белый не годится — у пункта в фокусе светлый фон.
    return <Icon className={OPTION_NEEDS_CLASS} style={{ fontSize: "12px", color: MISSING_COLOR, alignSelf: "center" }} />;
};

// Стрелка — когда модель нужно скачать: не скачана и не качается сейчас
// (то же условие, при котором пульсирует кнопка загрузки, ModelActionButton).
function downloadNeeds(state: ModelDownloadState): ProviderNeeds | undefined {
    const needsDownload = !state.isDownloaded && !state.isDownloading;
    return needsDownload ? "download" : undefined;
}

function keyNeeds(hasKey: boolean): ProviderNeeds | undefined {
    return hasKey ? undefined : "key";
}

/**
 * Label of an item in the OCR and translation provider lists. One layout for
 * both lists so the labels look the same everywhere:
 *   [lock] Name [icon] (variant) [needs]              note
 * - variant: which engine is behind the item ("Chrome", "en→ru"), small and grey;
 * - needs: что методу не хватает для работы — см. ProviderNeeds;
 * - note: right-aligned; its colour carries the meaning: grey hint or
 *   orange warning.
 */
const ProviderOptionLabel: VFC<{
    name: string;
    variant?: string;
    icon?: ReactNode;
    locked?: boolean;
    needs?: ProviderNeeds;
    note?: string;
    noteKind?: "hint" | "warning";
}> = ({ name, variant, icon, locked = false, needs, note, noteKind = "hint" }) => (
    // Baseline alignment keeps the small grey text on the same line as the
    // name without per-item translateY tweaks; icons are centred separately.
    <span style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: "8px", width: "100%", height: "20px", lineHeight: "20px" }}>
        <span style={{ display: "flex", alignItems: "baseline", gap: "4px" }}>
            {locked && <HiLockClosed style={{ fontSize: "12px", color: "#888", alignSelf: "center" }} />}
            <span>{name}</span>
            {icon && <span style={{ display: "flex", alignSelf: "center", fontSize: "12px" }}>{icon}</span>}
            {variant && <span style={{ fontSize: "10px", opacity: 0.7 }}>({variant})</span>}
            {needs && <ProviderNeedsIcon needs={needs} />}
        </span>
        {note && (
            <span
                className={OPTION_NOTE_CLASS}
                style={{ fontSize: "10px", fontStyle: "italic", whiteSpace: "nowrap", color: noteKind === "warning" ? WARNING_COLOR : HINT_COLOR }}
            >
                {note}
            </span>
        )}
    </span>
);

// Shared wording for the list note and the description warning, so that both
// say the same thing about every provider that may be blocked from Russia.
const RUSSIA_NOTE = "может не работать из РФ";

/** Orange warning line in a provider description (same look for all providers). */
const ProviderWarning: VFC<{ children: ReactNode }> = ({ children }) => (
    <div style={{ color: WARNING_COLOR, marginTop: "6px" }}>{children}</div>
);

// Кнопки загрузки моделей, к которым умеет прокручивать вкладка.
type ModelActionTarget = 'chromescreenai-action' | 'rapidocr-action' | 'ct2-action' | 'opusmt-action';

interface TabTranslationProps {
    scrollTarget?: string | null;
    onScrolled?: () => void;
}

// Проверка ключа — это OAuth + список моделей: не всякая неудача означает
// «неверный ключ», поэтому текст различает эти случаи.
// Оба метода GigaChat (прямой и «плюс» с контекстом) используют один ключ,
// одну кнопку ключа и одну проверку.
const isGigachatProvider = (provider: string): boolean =>
    provider === 'gigachat' || provider === 'gigachat_plus';

const gigachatErrorText = (reason: string): string =>
    reason.toLowerCase().includes('authorization key')
        ? `Ключ не принят: ${reason}`
        : `Проверка не прошла: ${reason}`;

export const TabTranslation: VFC<TabTranslationProps> = ({ scrollTarget, onScrolled }) => {
    const { settings, updateSetting } = useSettings();
    const [gigachatKeyStatus, setGigachatKeyStatus] = useState<'unknown' | 'checking' | 'ok' | 'invalid'>('unknown');
    const [gigachatKeyError, setGigachatKeyError] = useState('');

    const checkGigachatKey = useCallback(async (keyOverride?: string, notify = false) => {
        const key = keyOverride !== undefined ? keyOverride : settings.gigachatApiKey;
        if (!key) {
            setGigachatKeyStatus('unknown');
            setGigachatKeyError('');
            return;
        }

        setGigachatKeyStatus('checking');
        setGigachatKeyError('');
        try {
            const result = await call<[], { ok: boolean; reason: string }>('check_gigachat_key');
            if (result?.ok) {
                setGigachatKeyStatus('ok');
                if (notify) {
                    toaster.toast({ title: 'GigaChat', body: 'Ключ принят', duration: 2500 });
                }
            } else {
                const reason = result?.reason || 'неизвестная причина';
                setGigachatKeyStatus('invalid');
                setGigachatKeyError(reason);
                if (notify) {
                    toaster.toast({
                        title: 'GigaChat',
                        body: gigachatErrorText(reason),
                        duration: 4000,
                        critical: true,
                    });
                }
            }
        } catch (e) {
            setGigachatKeyStatus('invalid');
            setGigachatKeyError('не удалось проверить');
            if (notify) {
                toaster.toast({
                    title: 'GigaChat',
                    body: 'Не удалось проверить ключ',
                    duration: 4000,
                    critical: true,
                });
            }
        }
    }, [settings.gigachatApiKey]);

    // Проверяем при входе на вкладку с выбранным GigaChat; после сохранения
    // ключ проверяется из onSave, когда бэкенд уже записал значение.
    useEffect(() => {
        if (isGigachatProvider(settings.translationProvider) && settings.gigachatApiKey) {
            checkGigachatKey();
        } else {
            setGigachatKeyStatus('unknown');
            setGigachatKeyError('');
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [settings.translationProvider]);

    const gigachatDotColor = !settings.gigachatApiKey
        ? "#ff6b6b"
        : gigachatKeyStatus === 'ok'
            ? "#4caf50"
            : gigachatKeyStatus === 'invalid'
                ? "#ff6b6b"
                : "#f0b429";

    const chromescreenaiActionRef = useRef<HTMLDivElement>(null);
    const rapidocrActionRef = useRef<HTMLDivElement>(null);
    const ct2ActionRef = useRef<HTMLDivElement>(null);
    const opusmtActionRef = useRef<HTMLDivElement>(null);
    const csai = useChromeScreenAIStatus();
    const nllb = useNllbModelStatus();
    const opusmt = useOpusMtModelStatus();
    const rapidocr = useRapidOCRStatus();
    // RapidOCR — необязательный движок: его пакеты не входят в базовый архив.
    // Пока статус не пришёл, пункт не скрываем, чтобы список не мигал.
    const rapidocrSupported = rapidocr.status?.supported !== false;

    // Dropdown из Steam запоминает пункты и не перерисовывает их, пока не
    // сменится выбранный вариант: после удаления модели значок «нужна
    // загрузка» не появлялся, пока не выберешь другой метод. Ключ из всех
    // значков списка пересоздаёт Dropdown, когда какой-то из них меняется.
    const ocrListKey = [
        downloadNeeds(rapidocr),
        downloadNeeds(csai),
        keyNeeds(!!settings.googleApiKey),
        keyNeeds(!!settings.geminiApiKey),
    ].join("|");
    const translationListKey = [
        keyNeeds(!!settings.yandexApiKey && !!settings.yandexFolderId),
        keyNeeds(!!settings.gigachatApiKey),
        keyNeeds(!!settings.openaiBaseUrl && !!settings.openaiModel),
        downloadNeeds(nllb),
        downloadNeeds(opusmt),
        keyNeeds(!!settings.googleApiKey),
    ].join("|");
    const [cacheEntries, setCacheEntries] = useState<number | null>(null);

    const refreshCacheStats = useCallback(async () => {
        try {
            const stats = await call<[], { entries: number }>('get_translation_cache_stats');
            setCacheEntries(stats?.entries ?? 0);
        } catch {
            setCacheEntries(null);
        }
    }, []);

    useEffect(() => {
        if (settings.translationCacheEnabled) refreshCacheStats();
    }, [settings.translationCacheEnabled, refreshCacheStats]);

    useEffect(() => {
        if (!scrollTarget) return;
        // Цель приходит с бэкенда (readiness.py) как «<id метода>-action».
        // Record по ModelActionTarget: забытая кнопка — ошибка TypeScript, а не
        // молчаливое «не прокрутилось» (так было с Opus-MT). Неизвестная
        // цель (метод без кнопки здесь) — просто открытая вкладка без прокрутки.
        const actionRefs: Record<ModelActionTarget, RefObject<HTMLDivElement>> = {
            'chromescreenai-action': chromescreenaiActionRef,
            'rapidocr-action': rapidocrActionRef,
            'ct2-action': ct2ActionRef,
            'opusmt-action': opusmtActionRef,
        };
        // hasOwnProperty, а не `in`: `in` пропустил бы и унаследованные
        // ключи объекта («toString»).
        const ref = Object.prototype.hasOwnProperty.call(actionRefs, scrollTarget)
            ? actionRefs[scrollTarget as ModelActionTarget]
            : null;

        // Wait for Steam's tab transition + focus router to settle before scrolling, otherwise our scroll gets overridden.
        const timeoutId = setTimeout(() => {
            const el = ref?.current as HTMLElement | null;
            if (el) {
                el.focus({ preventScroll: true });
                el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
            onScrolled?.();
        }, 400);

        return () => clearTimeout(timeoutId);
    }, [scrollTarget]);

    const isCT2 = settings.translationProvider === 'ct2';
    const filteredLanguageOptions = isCT2
        ? languageOptions.filter(lang => lang.data !== "auto")
        : languageOptions;

    const placeholderOption = settings.inputLanguage === '' ? [selectLanguageOption] : [];
    const inputLanguageOptions = settings.ocrProvider === 'rapidocr' && rapidocrSupported
        ? [...placeholderOption, ...filteredLanguageOptions.filter(lang => rapidocrLanguages.has(lang.data))]
        : [...placeholderOption, ...filteredLanguageOptions];

    // Reset input language if it's not supported by the current OCR provider
    useEffect(() => {
        if (settings.initialized && settings.ocrProvider === 'rapidocr' && rapidocrSupported
            && settings.inputLanguage !== '' && !rapidocrLanguages.has(settings.inputLanguage)) {
            updateSetting('inputLanguage', '', 'Исходный язык');
        }
    }, [settings.initialized, settings.ocrProvider, rapidocrSupported]);

    // When switching to CT2, if source is auto-detect, clear it so user picks a specific language
    useEffect(() => {
        if (settings.initialized && isCT2 && settings.inputLanguage === 'auto') {
            updateSetting('inputLanguage', '', 'Исходный язык');
        }
    }, [settings.initialized, settings.translationProvider]);

    return (
        <div>
            <PanelSection title="Языки">
                <PanelSectionRow>
                    <DropdownItem
                        layout="below"
                        label="Исходный язык"
                        description={isCT2
                            ? "Язык исходного текста (автоопределение недоступно для оффлайн-перевода)"
                            : settings.ocrProvider === 'rapidocr' && rapidocrSupported
                                ? "Язык исходного текста для распознавания"
                                : "Язык исходного текста (выберите автоопределение, если не уверены)"}
                        rgOptions={inputLanguageOptions}
                        selectedOption={settings.inputLanguage}
                        onChange={(option: any) => updateSetting('inputLanguage', option.data, 'Исходный язык')}
                    />
                </PanelSectionRow>

                <PanelSectionRow>
                    <DropdownItem
                        layout="below"
                        label="Язык перевода"
                        description="Язык, на который переводить текст"
                        rgOptions={[...(settings.targetLanguage === '' ? [selectLanguageOption] : []), ...outputLanguageOptions]}
                        selectedOption={settings.targetLanguage}
                        onChange={(option: any) => updateSetting('targetLanguage', option.data, 'Язык перевода')}
                    />
                </PanelSectionRow>
            </PanelSection>

            <PanelSection title="Распознавание">
                {/* OCR Provider Selection */}
                <PanelSectionRow>
                    <Field
                        label="Метод распознавания текста"
                        childrenContainerWidth="max"
                        childrenLayout="below"
                        focusable={false}
                    >
                        <Focusable style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                            <div className="dt-ocr-dropdown-wrapper" style={{ flex: 1 }}>
                                {/* See OPTION_NOTE_CLASS: notes and marks are hidden on the closed button only. */}
                                <style>{`.dt-ocr-dropdown-wrapper .${OPTION_NOTE_CLASS}, .dt-ocr-dropdown-wrapper .${OPTION_NEEDS_CLASS} { display: none !important; }`}</style>
                            <Dropdown
                                key={ocrListKey}
                                rgOptions={[
                                    // Движок RapidOCR не входит в каждый архив.
                                    // Если он уже выбран в настройках, оставляем
                                    // пункт видимым с пометкой: иначе Dropdown
                                    // показал бы пустое значение вместо причины.
                                    ...(rapidocrSupported
                                        ? [{ label: <ProviderOptionLabel name="Локально" variant="RapidOCR" needs={downloadNeeds(rapidocr)} note="лучшая для EN игр" />, data: "rapidocr" }]
                                        : settings.ocrProvider === 'rapidocr'
                                            ? [{ label: <ProviderOptionLabel name="Локально" variant="RapidOCR" note="недоступен в этой сборке" noteKind="warning" />, data: "rapidocr" }]
                                            : []),
                                    { label: <ProviderOptionLabel name="Локально" variant="Chrome" needs={downloadNeeds(csai)} note="★ рекомендуемый" />, data: "chromescreenai" },
                                    { label: <ProviderOptionLabel name="OCR.space" note={RUSSIA_NOTE} noteKind="warning" />, data: "ocrspace" },
                                    { label: <ProviderOptionLabel name="Google Cloud" needs={keyNeeds(!!settings.googleApiKey)} note={RUSSIA_NOTE} noteKind="warning" />, data: "googlecloud" },
                                    { label: <ProviderOptionLabel name="Gemini Vision" icon={<BsStars />} needs={keyNeeds(!!settings.geminiApiKey)} note={RUSSIA_NOTE} noteKind="warning" />, data: "gemini_vision" }
                                ]}
                                selectedOption={settings.ocrProvider}
                                onChange={(option) => {
                                    updateSetting('ocrProvider', option.data, 'Метод распознавания');
                                    if (rapidocrSupported && option.data === 'rapidocr' && settings.inputLanguage !== '' && !rapidocrLanguages.has(settings.inputLanguage)) {
                                        updateSetting('inputLanguage', '', 'Исходный язык');
                                    }
                                }}
                            />
                            </div>
                            {settings.ocrProvider === 'googlecloud' && (
                                <DialogButton
                                    onClick={() => {
                                        showModal(
                                            <ApiKeyModal
                                                currentKey={settings.googleApiKey}
                                                onSave={(key) => updateSetting('googleApiKey', key, 'API-ключ Google Cloud')}
                                                title="API-ключ Google Cloud"
                                                keyEntryMethod="googlecloud"
                                                description="Введите ваш API-ключ Google Cloud для сервисов Vision и Translation."
                                            />
                                        );
                                    }}
                                    style={{ minWidth: "40px", width: "40px", padding: "10px 0" }}
                                >
                                    <div style={{ position: "relative", display: "inline-flex" }}>
                                        <HiKey />
                                        <div style={{
                                            position: "absolute",
                                            bottom: "-8px",
                                            right: "-6px",
                                            width: "6px",
                                            height: "6px",
                                            borderRadius: "50%",
                                            backgroundColor: settings.googleApiKey ? "#4caf50" : "#ff6b6b"
                                        }} />
                                    </div>
                                </DialogButton>
                            )}
                            {settings.ocrProvider === 'gemini_vision' && (
                                <DialogButton
                                    onClick={() => {
                                        showModal(
                                            <ApiKeyModal
                                                currentKey={settings.geminiApiKey}
                                                onSave={(key) => updateSetting('geminiApiKey', key, 'API-ключ Gemini')}
                                                title="API-ключ Gemini"
                                                keyEntryMethod="gemini_vision"
                                                description="Введите бесплатный API-ключ Gemini с aistudio.google.com."
                                            />
                                        );
                                    }}
                                    style={{ minWidth: "40px", width: "40px", padding: "10px 0" }}
                                >
                                    <div style={{ position: "relative", display: "inline-flex" }}>
                                        <HiKey />
                                        <div style={{
                                            position: "absolute",
                                            bottom: "-8px",
                                            right: "-6px",
                                            width: "6px",
                                            height: "6px",
                                            borderRadius: "50%",
                                            backgroundColor: settings.geminiApiKey ? "#4caf50" : "#ff6b6b"
                                        }} />
                                    </div>
                                </DialogButton>
                            )}
                            {settings.ocrProvider === 'chromescreenai' && (
                                <ModelActionButton state={csai} actionRef={chromescreenaiActionRef} />
                            )}
                            {settings.ocrProvider === 'rapidocr' && rapidocrSupported && (
                                <ModelActionButton state={rapidocr} actionRef={rapidocrActionRef} />
                            )}
                        </Focusable>
                    </Field>
                </PanelSectionRow>
                {settings.ocrProvider === 'gemini_vision' && (
                    <GeminiModelSelector
                        selectedModel={settings.geminiModel}
                        hasApiKey={!!settings.geminiApiKey}
                        onChange={(model) => updateSetting('geminiModel', model, 'Модель Gemini')}
                    />
                )}
                <PanelSectionRow>
                    <Field
                        focusable={true}
                        childrenContainerWidth="max"
                        childrenLayout="below"
                    >
                        <div style={{ color: "#8b929a", fontSize: "12px", lineHeight: "1.6", paddingLeft: "4px", paddingTop: "4px" }}>
                            {settings.ocrProvider === 'rapidocr' && !rapidocrSupported && (
                                <ProviderWarning>
                                    RapidOCR не входит в эту сборку плагина. Выберите другой метод распознавания.
                                </ProviderWarning>
                            )}
                            {settings.ocrProvider === 'rapidocr' && rapidocrSupported && (
                                <>
                                    <div style={{ display: "inline-flex", flexDirection: "column" }}>
                                        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                            <img src={steamdeckLogo} alt="" style={{ height: "18px" }} />
                                            <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Локально (RapidOCR)</span>
                                        </div>
                                        <ModelHeadingProgressBar state={rapidocr} />
                                    </div>
                                    <ModelStatusIndicator state={rapidocr} />
                                    <ModelDownloadError state={rapidocr} />
                                    <ProviderRating quality={1} speed={1} />
                                    <DataFlowBadge flow={OCR_DATA_FLOW.rapidocr} />
                                    <div>- Распознавание без интернета, данные не покидают устройство</div>
                                    <div>- Требуется разовая загрузка модели (75 МБ)</div>
                                    <div>- Настраиваемые параметры</div>
                                </>
                            )}
                            {settings.ocrProvider === 'chromescreenai' && (
                                <>
                                    <div style={{ display: "inline-flex", flexDirection: "column" }}>
                                        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                            <img src={chromeLogo} alt="" style={{ height: "18px" }} />
                                            <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Локально (Chrome Screen AI)</span>
                                        </div>
                                        <ModelHeadingProgressBar state={csai} />
                                    </div>
                                    <ModelStatusIndicator state={csai} />
                                    <ModelDownloadError state={csai} />
                                    <ProviderRating quality={3} speed={2} />
                                    <DataFlowBadge flow={OCR_DATA_FLOW.chromescreenai} />
                                    <div>- Распознавание без интернета, данные не покидают устройство</div>
                                    <div>- Требуется разовая загрузка движка (120 МБ)</div>
                                    <div>- Сам определяет язык, более 70 языков</div>
                                    <div style={{ marginTop: "6px", fontStyle: "italic", color: "#5f6268", fontSize: "10px" }}>
                                        Скачивается по запросу с публичного сервера Google
                                    </div>
                                    <div style={{ fontStyle: "italic", color: "#5f6268", fontSize: "10px" }}>
                                        Плагин не связан с Google и не одобрен им
                                    </div>
                                </>
                            )}
                            {settings.ocrProvider === 'ocrspace' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={ocrspaceLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>OCR.space</span>
                                    </div>
                                    <ProviderRating quality={2} speed={3} />
                                    <DataFlowBadge flow={OCR_DATA_FLOW.ocrspace} />
                                    <div>- Бесплатный облачный OCR API (серверы в ЕС)</div>
                                    <div>- Лимиты: 500/день и 10/10 мин</div>
                                    <ProviderWarning>
                                        Может не работать из РФ: сервис бывает недоступен с российских адресов. Нужен VPN или прокси, иначе выберите локальное распознавание.
                                    </ProviderWarning>
                                </>
                            )}
                            {settings.ocrProvider === 'googlecloud' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={googlecloudLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Google Cloud Vision</span>
                                    </div>
                                    <ProviderRating quality={3} speed={3} />
                                    <DataFlowBadge flow={OCR_DATA_FLOW.googlecloud} />
                                    <div>- Лучшая точность и скорость</div>
                                    <div>- Идеален для сложного и стилизованного текста</div>
                                    <div>- Требуется API-ключ</div>
                                    {!settings.googleApiKey && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>Необходимо добавить API-ключ</div>
                                    )}
                                    <ProviderWarning>
                                        Может не работать из РФ: Google ограничивает облачные сервисы для России, а российской картой их не оплатить. Если распознавание не работает, выберите локальное.
                                    </ProviderWarning>
                                </>
                            )}
                            {settings.ocrProvider === 'gemini_vision' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={geminiLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Gemini Vision</span>
                                    </div>
                                    <ProviderRating quality={3} speed={1} />
                                    <DataFlowBadge flow={OCR_DATA_FLOW.gemini_vision} />
                                    <div>- Распознавание и перевод на основе ИИ</div>
                                    <div>- Высокая точность, перевод с учётом контекста</div>
                                    <div>- Бесплатный API-ключ на aistudio.google.com</div>
                                    {!settings.geminiApiKey && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>Необходимо добавить API-ключ Gemini</div>
                                    )}
                                    <ProviderWarning>
                                        Может не работать из РФ: Google ограничивает доступ к Gemini по региону. Нужен VPN или прокси, иначе выберите локальное распознавание.
                                    </ProviderWarning>
                                </>
                            )}
                        </div>
                    </Field>
                </PanelSectionRow>

                {settings.ocrProvider === 'rapidocr' && rapidocrSupported && (
                    <PanelSectionRow>
                        <ToggleField
                            label="Быстрое распознавание"
                            description="Держать движок распознавания загруженным в память между переводами"
                            checked={settings.rapidocrPersistentMode}
                            onChange={(value) => {
                                updateSetting('rapidocrPersistentMode', value, 'RapidOCR: быстрое распознавание');
                            }}
                        />
                    </PanelSectionRow>
                )}

                {settings.ocrProvider === 'chromescreenai' && (
                    <PanelSectionRow>
                        <ToggleField
                            label="Быстрое распознавание"
                            description="Держать движок распознавания загруженным в память между переводами"
                            checked={settings.chromeScreenAiPersistentMode}
                            onChange={(value) => {
                                updateSetting('chromeScreenAiPersistentMode', value, 'Chrome Screen AI: быстрое распознавание');
                            }}
                        />
                    </PanelSectionRow>
                )}

                {settings.ocrProvider !== 'ocrspace' && settings.ocrProvider !== 'gemini_vision' && settings.ocrProvider !== 'chromescreenai'
                    && (settings.ocrProvider !== 'rapidocr' || rapidocrSupported) && (
                    <PanelSectionRow>
                        <ToggleField
                            label="Настройка распознавания"
                            description="Тонкая настройка параметров распознавания текста. Может улучшить или ухудшить результат"
                            checked={settings.customRecognitionSettings}
                            onChange={(value) => {
                                updateSetting('customRecognitionSettings', value, 'Настройка распознавания');
                                if (!value) {
                                    // Turning fine-tuning off returns every threshold to its default
                                    updateSetting('rapidocrConfidence', SETTINGS_DEFAULTS.rapidocrConfidence, 'RapidOCR: уверенность распознавания');
                                    updateSetting('rapidocrBoxThresh', SETTINGS_DEFAULTS.rapidocrBoxThresh, 'RapidOCR: чувствительность обнаружения');
                                    updateSetting('rapidocrUnclipRatio', SETTINGS_DEFAULTS.rapidocrUnclipRatio, 'RapidOCR: расширение рамок');
                                    updateSetting('confidenceThreshold', SETTINGS_DEFAULTS.confidenceThreshold, 'Google Cloud: уверенность распознавания');
                                }
                            }}
                        />
                    </PanelSectionRow>
                )}

                {settings.customRecognitionSettings && settings.ocrProvider === 'rapidocr' && rapidocrSupported && (
                    <>
                        <PanelSectionRow>
                            <SliderField
                                value={settings.rapidocrConfidence ?? SETTINGS_DEFAULTS.rapidocrConfidence}
                                max={1.0}
                                min={0.0}
                                step={0.05}
                                label="Уверенность распознавания"
                                description="Выше = меньше шума, но можно пропустить текст. Ниже = больше текста, но больше ошибок"
                                showValue={true}
                                onChange={(value) => {
                                    updateSetting('rapidocrConfidence', value, 'RapidOCR: уверенность распознавания');
                                }}
                            />
                        </PanelSectionRow>
                        <PanelSectionRow>
                            <SliderField
                                value={settings.rapidocrBoxThresh ?? SETTINGS_DEFAULTS.rapidocrBoxThresh}
                                max={1.0}
                                min={0.1}
                                step={0.05}
                                label="Чувствительность обнаружения"
                                description="Ниже = больше областей с текстом, лучше для мелкого текста. Выше = меньше областей, но увереннее"
                                showValue={true}
                                onChange={(value) => {
                                    updateSetting('rapidocrBoxThresh', value, 'RapidOCR: чувствительность обнаружения');
                                }}
                            />
                        </PanelSectionRow>
                        <PanelSectionRow>
                            <SliderField
                                value={settings.rapidocrUnclipRatio ?? SETTINGS_DEFAULTS.rapidocrUnclipRatio}
                                max={3.0}
                                min={1.0}
                                step={0.1}
                                label="Расширение рамок"
                                description="Выше = крупнее рамки текста, помогает захватить целые слова. Ниже = рамки плотнее к тексту"
                                showValue={true}
                                onChange={(value) => {
                                    updateSetting('rapidocrUnclipRatio', value, 'RapidOCR: расширение рамок');
                                }}
                            />
                        </PanelSectionRow>
                    </>
                )}

                {settings.customRecognitionSettings && settings.ocrProvider === 'googlecloud' && (
                    <PanelSectionRow>
                        <SliderField
                            value={settings.confidenceThreshold}
                            max={1.0}
                            min={0.0}
                            step={0.05}
                            label="Уверенность распознавания текста"
                            description="Минимальный уровень уверенности для распознанного текста (выше = меньше ложных срабатываний)"
                            showValue={true}
                            valueSuffix=""
                            onChange={(value) => {
                                updateSetting('confidenceThreshold', value, 'Google Cloud: уверенность распознавания');
                            }}
                        />
                    </PanelSectionRow>
                )}

            </PanelSection>

            <PanelSection title="Перевод">
                <PanelSectionRow>
                    <Field
                        label="Метод перевода текста"
                        childrenContainerWidth="max"
                        childrenLayout="below"
                        focusable={false}
                    >
                        {settings.ocrProvider === 'gemini_vision' ? (
                            <Dropdown
                                rgOptions={[
                                    // No note here: this disabled dropdown never opens, so the
                                    // note would only crowd the button. The warning is already
                                    // shown in the OCR list and description.
                                    { label: <ProviderOptionLabel name="Gemini Vision" icon={<BsStars />} locked />, data: "gemini_vision" }
                                ]}
                                selectedOption="gemini_vision"
                                disabled={true}
                                onChange={() => {}}
                            />
                        ) : (
                        <Focusable style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                            <div className="dt-trans-dropdown-wrapper" style={{ flex: 1 }}>
                                {/* See OPTION_NOTE_CLASS: notes and marks are hidden on the closed button only. */}
                                <style>{`.dt-trans-dropdown-wrapper .${OPTION_NOTE_CLASS}, .dt-trans-dropdown-wrapper .${OPTION_NEEDS_CLASS} { display: none !important; }`}</style>
                                <Dropdown
                                    key={translationListKey}
                                    rgOptions={[
                                        // What works from Russia goes first: users tend to pick
                                        // from the top of the list. Only the order changed; the
                                        // saved setting is the "data" value, not the position.
                                        { label: <ProviderOptionLabel name="Яндекс" needs={keyNeeds(!!settings.yandexApiKey && !!settings.yandexFolderId)} />, data: "yandex" },
                                        { label: <ProviderOptionLabel name="GigaChat" needs={keyNeeds(!!settings.gigachatApiKey)} />, data: "gigachat" },
                                        { label: <ProviderOptionLabel name="GigaChat+" needs={keyNeeds(!!settings.gigachatApiKey)} note="с контекстом" />, data: "gigachat_plus" },
                                        { label: <ProviderOptionLabel name="OpenAI-совместимый" needs={keyNeeds(!!settings.openaiBaseUrl && !!settings.openaiModel)} />, data: "openai_compatible" },
                                        { label: <ProviderOptionLabel name="OpenAI+" needs={keyNeeds(!!settings.openaiBaseUrl && !!settings.openaiModel)} note="с контекстом" />, data: "openai_plus" },
                                        { label: <ProviderOptionLabel name="MyMemory" />, data: "mymemory" },
                                        { label: <ProviderOptionLabel name="Локально" needs={downloadNeeds(nllb)} />, data: "ct2" },
                                        { label: <ProviderOptionLabel name="Локально" variant="en→ru" needs={downloadNeeds(opusmt)} note="лёгкая" />, data: "opusmt" },
                                        { label: <ProviderOptionLabel name="Google Translate" note={RUSSIA_NOTE} noteKind="warning" />, data: "freegoogle" },
                                        { label: <ProviderOptionLabel name="Google Cloud" needs={keyNeeds(!!settings.googleApiKey)} note={RUSSIA_NOTE} noteKind="warning" />, data: "googlecloud" }
                                    ]}
                                    selectedOption={settings.translationProvider}
                                    onChange={(option) => updateSetting('translationProvider', option.data, 'Метод перевода')}
                                />
                            </div>
                            {settings.translationProvider === 'googlecloud' && (
                                <DialogButton
                                    onClick={() => {
                                        showModal(
                                            <ApiKeyModal
                                                currentKey={settings.googleApiKey}
                                                onSave={(key) => updateSetting('googleApiKey', key, 'API-ключ Google Cloud')}
                                                title="API-ключ Google Cloud"
                                                keyEntryMethod="googlecloud"
                                                description="Введите ваш API-ключ Google Cloud для сервисов перевода."
                                            />
                                        );
                                    }}
                                    style={{ minWidth: "40px", width: "40px", padding: "10px 0" }}
                                >
                                    <div style={{ position: "relative", display: "inline-flex" }}>
                                        <HiKey />
                                        <div style={{
                                            position: "absolute",
                                            bottom: "-8px",
                                            right: "-6px",
                                            width: "6px",
                                            height: "6px",
                                            borderRadius: "50%",
                                            backgroundColor: settings.googleApiKey ? "#4caf50" : "#ff6b6b"
                                        }} />
                                    </div>
                                </DialogButton>
                            )}
                            {settings.translationProvider === 'yandex' && (
                                <DialogButton
                                    onClick={() => {
                                        showModal(
                                            <ApiKeyModal
                                                currentKey={settings.yandexApiKey}
                                                currentFolderId={settings.yandexFolderId}
                                                onSave={(key) => updateSetting('yandexApiKey', key, 'API-ключ Яндекса')}
                                                onSaveFolderId={(folderId) => updateSetting('yandexFolderId', folderId, 'folder_id Яндекса')}
                                                title="Ключи Яндекс Облака"
                                                keyEntryMethod="yandex"
                                                description="Введите API-ключ сервисного аккаунта и folder_id каталога (роль ai.translate.user)."
                                            />
                                        );
                                    }}
                                    style={{ minWidth: "40px", width: "40px", padding: "10px 0" }}
                                >
                                    <div style={{ position: "relative", display: "inline-flex" }}>
                                        <HiKey />
                                        <div style={{
                                            position: "absolute",
                                            bottom: "-8px",
                                            right: "-6px",
                                            width: "6px",
                                            height: "6px",
                                            borderRadius: "50%",
                                            backgroundColor: (settings.yandexApiKey && settings.yandexFolderId) ? "#4caf50" : "#ff6b6b"
                                        }} />
                                    </div>
                                </DialogButton>
                            )}
                            {isGigachatProvider(settings.translationProvider) && (
                                <DialogButton
                                    onClick={() => {
                                        showModal(
                                            <ApiKeyModal
                                                currentKey={settings.gigachatApiKey}
                                                onSave={async (key) => {
                                                    const saved = await updateSetting('gigachatApiKey', key, 'Authorization Key GigaChat');
                                                    if (saved) checkGigachatKey(key, true);
                                                }}
                                                title="GigaChat"
                                                keyEntryMethod="gigachat"
                                                description="Authorization Key из личного кабинета developers.sber.ru: проект GigaChat API → «Настройки API» → «Получить ключ». Ключ показывают один раз."
                                                fieldLabel="Authorization Key"
                                            />
                                        );
                                    }}
                                    style={{ minWidth: "40px", width: "40px", padding: "10px 0" }}
                                >
                                    <div style={{ position: "relative", display: "inline-flex" }}>
                                        <HiKey />
                                        <div style={{
                                            position: "absolute",
                                            bottom: "-8px",
                                            right: "-6px",
                                            width: "6px",
                                            height: "6px",
                                            borderRadius: "50%",
                                            backgroundColor: gigachatDotColor
                                        }} />
                                    </div>
                                </DialogButton>
                            )}
                            {(settings.translationProvider === 'openai_compatible' || settings.translationProvider === 'openai_plus') && (
                                <DialogButton
                                    onClick={() => {
                                        showModal(
                                            <OpenAiSettingsModal
                                                current={{
                                                    baseUrl: settings.openaiBaseUrl,
                                                    model: settings.openaiModel,
                                                    apiKey: settings.openaiApiKey,
                                                }}
                                                keyEntryMethod={settings.translationProvider === 'openai_plus' ? 'openai_plus' : 'openai'}
                                                onSave={async ({ baseUrl, model, apiKey }) => {
                                                    const savedBaseUrl = await updateSetting('openaiBaseUrl', baseUrl, 'Адрес сервера');
                                                    const savedModel = await updateSetting('openaiModel', model, 'Название модели');
                                                    const savedKey = await updateSetting('openaiApiKey', apiKey, 'API-ключ');
                                                    return savedBaseUrl && savedModel && savedKey;
                                                }}
                                            />
                                        );
                                    }}
                                    style={{ minWidth: "40px", width: "40px", padding: "10px 0" }}
                                >
                                    <HiKey />
                                </DialogButton>
                            )}
                            {settings.translationProvider === 'mymemory' && (
                                <DialogButton
                                    onClick={() => {
                                        showModal(
                                            <ApiKeyModal
                                                currentKey={settings.myMemoryEmail}
                                                onSave={(email) => updateSetting('myMemoryEmail', email, 'Email для MyMemory')}
                                                title="Email для MyMemory"
                                                keyEntryMethod="mymemory"
                                                description="Необязательно. С email дневной лимит MyMemory вырастает с 5 000 до 50 000 символов. Адрес передаётся только сервису MyMemory."
                                                fieldLabel="Email"
                                                isPassword={false}
                                            />
                                        );
                                    }}
                                    style={{ minWidth: "40px", width: "40px", padding: "10px 0" }}
                                >
                                    <div style={{ position: "relative", display: "inline-flex" }}>
                                        <HiEnvelope />
                                        {/* Green once an email is set; no red dot without
                                            one, because the email is optional. */}
                                        {settings.myMemoryEmail && (
                                            <div style={{
                                                position: "absolute",
                                                bottom: "-8px",
                                                right: "-6px",
                                                width: "6px",
                                                height: "6px",
                                                borderRadius: "50%",
                                                backgroundColor: "#4caf50"
                                            }} />
                                        )}
                                    </div>
                                </DialogButton>
                            )}
                            {settings.translationProvider === 'ct2' && (
                                <ModelActionButton state={nllb} actionRef={ct2ActionRef} />
                            )}
                            {settings.translationProvider === 'opusmt' && (
                                <ModelActionButton state={opusmt} actionRef={opusmtActionRef} />
                            )}
                        </Focusable>
                        )}
                    </Field>
                </PanelSectionRow>

                <PanelSectionRow>
                    <Field
                        focusable={true}
                        childrenContainerWidth="max"
                        childrenLayout="below"
                    >
                        <div style={{ color: "#8b929a", fontSize: "12px", lineHeight: "1.6", paddingLeft: "4px", paddingTop: "4px" }}>
                            {settings.ocrProvider === 'gemini_vision' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={geminiLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Gemini Vision</span>
                                    </div>
                                    <ProviderRating quality={3} speed={1} />
                                    <DataFlowBadge flow={OCR_DATA_FLOW.gemini_vision} />
                                    <div>- Перевод выполняется Gemini Vision</div>
                                    <div>- Распознавание и перевод за один шаг</div>
                                </>
                            )}
                            {settings.ocrProvider !== 'gemini_vision' && settings.translationProvider === 'freegoogle' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={googletranslateLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Google Translate</span>
                                    </div>
                                    <ProviderRating quality={2} speed={3} />
                                    <DataFlowBadge flow={TRANSLATION_DATA_FLOW.freegoogle} />
                                    <div>- Бесплатно, API-ключ не нужен</div>
                                    <div>- Хорошее качество для большинства языков</div>
                                    <ProviderWarning>
                                        Может не работать из РФ: Google блокирует часть российских адресов. Если перевод не появляется, выберите Яндекс или MyMemory.
                                    </ProviderWarning>
                                </>
                            )}
                            {settings.ocrProvider !== 'gemini_vision' && settings.translationProvider === 'mymemory' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        {/* The official mark is black on transparent and would vanish on
                                            the dark panel; a white round backing keeps it visible without
                                            altering the logo itself. */}
                                        <img src={mymemoryLogo} alt="" style={{ height: "18px", backgroundColor: "#ffffff", borderRadius: "50%" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>MyMemory</span>
                                    </div>
                                    <ProviderRating quality={1} speed={2} />
                                    <DataFlowBadge flow={TRANSLATION_DATA_FLOW.mymemory} />
                                    <div>- Бесплатно, API-ключ не нужен, работает из России</div>
                                    <div>- Качество ниже, чем у Google и Яндекса</div>
                                    <div>- Лимит 5 000 символов в день (примерно 5–15 экранов), с email — 50 000</div>
                                    {/* MyMemory is the default only so that the plugin works right
                                        after install; its free quota runs out fast, so the user is
                                        pointed to a lasting option right away. */}
                                    {settings.myMemoryEmail ? (
                                        <div style={{ marginTop: "6px" }}>- Email указан: лимит 50 000 символов в день</div>
                                    ) : (
                                        <div style={{ color: "#ffa726", marginTop: "6px" }}>
                                            Выбран по умолчанию, чтобы плагин можно было сразу попробовать. Надолго его не хватит: укажите email (кнопка с конвертом справа), а лучше переключитесь на Яндекс.
                                        </div>
                                    )}
                                </>
                            )}
                            {settings.ocrProvider !== 'gemini_vision' && settings.translationProvider === 'googlecloud' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={googlecloudLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Google Cloud Translation</span>
                                    </div>
                                    <ProviderRating quality={3} speed={3} />
                                    <DataFlowBadge flow={TRANSLATION_DATA_FLOW.googlecloud} />
                                    <div>- Высокое качество перевода</div>
                                    <div>- Требуется API-ключ</div>
                                    {!settings.googleApiKey && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>Необходимо добавить API-ключ</div>
                                    )}
                                    <ProviderWarning>
                                        Может не работать из РФ: Google ограничивает облачные сервисы для России, а российской картой их не оплатить. Если перевод не появляется, выберите Яндекс или MyMemory.
                                    </ProviderWarning>
                                </>
                            )}
                            {settings.ocrProvider !== 'gemini_vision' && settings.translationProvider === 'yandex' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={yandexTranslateLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Яндекс Перевод</span>
                                    </div>
                                    <ProviderRating quality={3} speed={3} />
                                    <DataFlowBadge flow={TRANSLATION_DATA_FLOW.yandex} />
                                    <div>- Работает из России</div>
                                    <div>- Требуется API-ключ и folder_id Яндекс Облака</div>
                                    {(!settings.yandexApiKey || !settings.yandexFolderId) && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>Необходимо добавить API-ключ и folder_id</div>
                                    )}
                                </>
                            )}
                            {settings.ocrProvider !== 'gemini_vision' && isGigachatProvider(settings.translationProvider) && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={gigachatLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>
                                            {settings.translationProvider === 'gigachat_plus' ? 'GigaChat+' : 'GigaChat'}
                                        </span>
                                    </div>
                                    {/* Скорость одна: «плюс» на старшей модели по замерам переводит
                                        экран примерно за то же время, что и обычный GigaChat. */}
                                    <ProviderRating quality={3} speed={2} />
                                    <DataFlowBadge flow={TRANSLATION_DATA_FLOW[settings.translationProvider]} />
                                    {settings.translationProvider === 'gigachat_plus' && (
                                        <>
                                            <div>- Перевод с контекстом: модель знает, какая это игра, и ведёт словарь имён и терминов</div>
                                            <div>- Чем дольше сессия, тем единообразнее имена, термины и обращения</div>
                                            <div>- Словарь сохраняется отдельно для каждой игры и пары языков и не пропадает после перезапуска</div>
                                            <div>- Неудачную запись словаря можно удалить кнопкой «Словарь игры» ниже</div>
                                            <div>- Выбирает самую сильную доступную модель GigaChat (сейчас Ultra) — у неё свой бесплатный лимит токенов</div>
                                            <div>- Если лимит закончится, плагин об этом скажет — переключитесь на обычный GigaChat</div>
                                        </>
                                    )}
                                    <div>- Работает из России</div>
                                    <div>- Требуется Authorization Key с developers.sber.ru (карта не нужна)</div>
                                    <div>- Бесплатно 365 млн токенов на 12 месяцев для физлица</div>
                                    <div>- Перевод идёт в один поток: чуть медленнее Яндекса</div>
                                    {settings.gigachatApiKey && gigachatKeyStatus === 'checking' && (
                                        <div style={{ color: "#f0b429", marginTop: "4px" }}>Проверяю ключ…</div>
                                    )}
                                    {settings.gigachatApiKey && gigachatKeyStatus === 'ok' && (
                                        <div style={{ color: "#4caf50", marginTop: "4px" }}>Ключ принят</div>
                                    )}
                                    {settings.gigachatApiKey && gigachatKeyStatus === 'invalid' && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>{gigachatErrorText(gigachatKeyError)}</div>
                                    )}
                                    {!settings.gigachatApiKey && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>Необходимо добавить Authorization Key</div>
                                    )}
                                </>
                            )}
                            {settings.ocrProvider !== 'gemini_vision' && settings.translationProvider === 'openai_compatible' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={openaiLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>OpenAI-совместимый</span>
                                    </div>
                                    <ProviderRating quality={3} speed={2} />
                                    <DataFlowBadge flow={TRANSLATION_DATA_FLOW.openai_compatible} />
                                    <div>- Подойдёт любой сервис с API OpenAI: DeepSeek, OpenRouter, Groq</div>
                                    <div>- Или сервер на своём ПК: Ollama, LM Studio — ключ не нужен</div>
                                    <div>- Нужны адрес сервера и название модели, их вводят вручную</div>
                                    <div>- Скорость и качество зависят от выбранной модели</div>
                                    <div>- Перевод идёт моделью: медленнее машинного перевода</div>
                                    {!settings.openaiBaseUrl && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>Необходимо указать адрес сервера</div>
                                    )}
                                    {!settings.openaiModel && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>Необходимо указать название модели</div>
                                    )}
                                </>
                            )}
                            {settings.ocrProvider !== 'gemini_vision' && settings.translationProvider === 'openai_plus' && (
                                <>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                                        <img src={openaiLogo} alt="" style={{ height: "18px" }} />
                                        <span style={{ fontWeight: "bold", color: "#dcdedf" }}>OpenAI+</span>
                                    </div>
                                    <ProviderRating quality={3} speed={2} />
                                    <DataFlowBadge flow={TRANSLATION_DATA_FLOW.openai_plus} />
                                    <div>- Перевод с контекстом: модель знает, какая это игра, и ведёт словарь имён и терминов</div>
                                    <div>- Словарь сохраняется отдельно для каждой игры и пары языков и не пропадает после перезапуска</div>
                                    <div>- Неудачную запись словаря можно удалить кнопкой «Словарь игры» ниже</div>
                                    <div>- Те же адрес, модель и ключ, что у OpenAI-совместимого</div>
                                    <div>- Скорость и качество зависят от модели; словарь добавляет около 2 000 символов к запросу</div>
                                    <div>- Если модель не держит формат, перевод останется, но словарь может не пополниться</div>
                                    {!settings.openaiBaseUrl && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>Необходимо указать адрес сервера</div>
                                    )}
                                    {!settings.openaiModel && (
                                        <div style={{ color: "#ff6b6b", marginTop: "4px" }}>Необходимо указать название модели</div>
                                    )}
                                </>
                            )}
                            {settings.ocrProvider !== 'gemini_vision' && settings.translationProvider === 'ct2' && (
                                <>
                                    <div style={{ display: "inline-flex", flexDirection: "column" }}>
                                        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                            <img src={steamdeckLogo} alt="" style={{ height: "18px" }} />
                                            <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Локально (NLLB-200 1.3B)</span>
                                        </div>
                                        <ModelHeadingProgressBar state={nllb} />
                                    </div>
                                    <ModelStatusIndicator state={nllb} />
                                    <ModelDownloadError state={nllb} />
                                    <ProviderRating quality={1} speed={1} />
                                    <DataFlowBadge flow={TRANSLATION_DATA_FLOW.ct2} />
                                    <div>- Оффлайн-перевод, приватность</div>
                                    <div>- Требуется разовая загрузка модели (1.4 ГБ)</div>
                                    <div>- Одна модель для большинства языков</div>
                                    <div>- Автоопределение языка не поддерживается</div>
                                    <div>- Экспериментальная поддержка</div>
                                    {(settings.inputLanguage === 'auto' || settings.inputLanguage === '') && (
                                        <div style={{ color: "#ffa726", marginTop: "6px" }}>
                                            Для оффлайн-перевода нужен конкретный исходный язык. Выберите его в разделе «Языки» выше.
                                        </div>
                                    )}
                                </>
                            )}
                            {settings.ocrProvider !== 'gemini_vision' && settings.translationProvider === 'opusmt' && (
                                <>
                                    <div style={{ display: "inline-flex", flexDirection: "column" }}>
                                        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                            <img src={steamdeckLogo} alt="" style={{ height: "18px" }} />
                                            <span style={{ fontWeight: "bold", color: "#dcdedf" }}>Локально (Opus-MT en→ru)</span>
                                        </div>
                                        <ModelHeadingProgressBar state={opusmt} />
                                    </div>
                                    <ModelStatusIndicator state={opusmt} />
                                    <ModelDownloadError state={opusmt} />
                                    <ProviderRating quality={1} speed={2} />
                                    <DataFlowBadge flow={TRANSLATION_DATA_FLOW.opusmt} />
                                    <div>- Оффлайн-перевод, приватность</div>
                                    <div>- Лёгкая модель: ~82 МБ вместо 1.4 ГБ</div>
                                    <div>- Быстрее NLLB, качество ниже</div>
                                    <div>- Только английский → русский</div>
                                    <div>- Экспериментальная поддержка</div>
                                    {(settings.inputLanguage !== 'en' || settings.targetLanguage !== 'ru') && (
                                        <div style={{ color: "#ffa726", marginTop: "6px" }}>
                                            Этот метод переводит только английский → русский. Выберите другую пару языков в разделе «Языки» выше или другой метод перевода.
                                        </div>
                                    )}
                                </>
                            )}
                        </div>
                    </Field>
                </PanelSectionRow>

                {/* То же условие, что у описаний GigaChat+ и OpenAI+ выше: с
                    Gemini Vision переводит Gemini, и их словари не используются. */}
                {settings.ocrProvider !== 'gemini_vision' &&
                    (settings.translationProvider === 'gigachat_plus' || settings.translationProvider === 'openai_plus') && (
                    <PanelSectionRow>
                        <ButtonItem
                            layout="below"
                            onClick={() => openGlossaryModal({
                                method: settings.translationProvider === 'openai_plus' ? 'openai_plus' : 'gigachat_plus',
                                model: settings.translationProvider === 'openai_plus' ? settings.openaiModel : undefined,
                                sourceLang: settings.inputLanguage,
                                targetLang: settings.targetLanguage,
                                // Подписи готовит вкладка: список языков живёт здесь, а импорт
                                // его из окна дал бы круговую зависимость вкладка ↔ окно.
                                sourceLabel: languageLabel(settings.inputLanguage),
                                targetLabel: languageLabel(settings.targetLanguage),
                            })}
                        >
                            Словарь игры
                        </ButtonItem>
                    </PanelSectionRow>
                )}

                {(settings.translationProvider === 'ct2' || settings.translationProvider === 'opusmt') && (
                    <PanelSectionRow>
                        <ToggleField
                            label="Быстрый перевод"
                            description="Держать модель перевода загруженной в память между переводами"
                            checked={settings.ct2PersistentMode}
                            onChange={(value) => {
                                updateSetting('ct2PersistentMode', value, 'Быстрый перевод');
                            }}
                        />
                    </PanelSectionRow>
                )}

                <PanelSectionRow>
                    <ToggleField
                        label="Кэшировать переводы"
                        description={<>
                            Сохранять переведённые предложения, чтобы не переводить их повторно и ускорить процесс.
                            <div style={{ display: "flex", alignItems: "center", gap: "5px", marginTop: "5px", fontSize: "11px", opacity: 0.6 }}>
                                <HiInformationCircle style={{ fontSize: "13px", flexShrink: 0 }} />
                                <span>Менее качественный движок может использовать результаты более качественного, но не наоборот</span>
                            </div>
                        </>}
                        checked={settings.translationCacheEnabled}
                        onChange={(value) => {
                            updateSetting('translationCacheEnabled', value, 'Кэшировать переводы');
                            if (value) refreshCacheStats();
                        }}
                    />
                </PanelSectionRow>

                {settings.translationCacheEnabled && (
                    <PanelSectionRow>
                        <ButtonItem
                            layout="below"
                            onClick={() => showModal(<CacheEntriesModal onCleared={refreshCacheStats} />)}
                        >
                            Просмотр кэша переводов
                        </ButtonItem>
                    </PanelSectionRow>
                )}

                {settings.translationCacheEnabled && cacheEntries !== null && (
                    <PanelSectionRow>
                        <div style={{ width: "100%", textAlign: "center", fontSize: "12px", color: "#8b929a" }}>В кэше записей: {cacheEntries}</div>
                    </PanelSectionRow>
                )}
            </PanelSection>
            <BottomSpacer />
        </div>
    );
};

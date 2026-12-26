// steamCompat.ts - Compatibility layer for Steam internals that Decky Loader 3.x and 4.x
// expose in different ways. The same plugin build must work on both.
//
// @decky/ui is not bundled into the plugin: Decky provides its own copy at runtime.
// The dependency stays at 4.x on purpose, so that the types do not offer functions
// that are missing in Decky 3.x.

import * as DeckyUI from "@decky/ui";
import { logger } from "./Logger";

// Layers on which Steam draws its UI relative to the game
export enum UIComposition {
    Hidden = 0,
    Notification = 1,
    Overlay = 2,
    Opaque = 3,
    OverlayKeyboard = 4,
}

type CompositionHook = (composition: UIComposition) => void;
type FindVar = (filter: (candidate: unknown) => boolean) => unknown;

// Steam's code is minified, so the hook is recognized by the methods it calls, not by name.
// The last check excludes the store that implements these methods.
const isCompositionHook = (candidate: unknown): boolean => {
    if (typeof candidate !== "function") return false;

    const source = candidate.toString();
    return (
        source.includes("AddMinimumCompositionStateRequest") &&
        source.includes("ChangeMinimumCompositionStateRequest") &&
        source.includes("RemoveMinimumCompositionStateRequest") &&
        !source.includes("m_mapCompositionStateRequests")
    );
};

const findCompositionHook = (): CompositionHook | undefined => {
    // Decky 3.x: the hook is among the exports of Steam's modules
    const exportedHook = DeckyUI.findModuleExport(isCompositionHook);
    if (exportedHook) return exportedHook;

    // Decky 4.x: the hook is an internal variable of a module. Only findVar sees those,
    // and Decky 3.x does not have it
    const findVar = (DeckyUI as { findVar?: FindVar }).findVar;
    return findVar?.(isCompositionHook) as CompositionHook | undefined;
};

const steamCompositionHook = findCompositionHook();
if (!steamCompositionHook) {
    logger.error("SteamCompat", "Steam UI composition hook not found, the overlay may not show above the game");
}

// Without the hook the overlay may stay behind the game, but the plugin does not crash
const skipComposition: CompositionHook = () => {};

// Asks Steam to draw its UI above the game while the calling component is mounted
export const useUIComposition: CompositionHook = steamCompositionHook ?? skipComposition;

"use client";

import { useSyncExternalStore } from "react";

const subscribe = () => () => {};

/**
 * False in the server-rendered HTML and during hydration, true once React is live.
 *
 * The page is visible before its JavaScript is ready; clicks or typing in that window
 * are lost (especially on a busy computer). Disable inputs until this is true.
 */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
}

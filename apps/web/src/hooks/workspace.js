import { createContext, useContext, useState, useEffect } from "react";
import { api } from "../services/api";
export const Workspace = createContext(null);
export const useWorkspace = () => useContext(Workspace);
export function useRecord(path) {
  const { revision } = useWorkspace();
  const [state, set] = useState({});
  useEffect(() => {
    let active = true,
      timer;
    if (!path) return;
    async function refresh() {
      try {
        const item = await api(path);
        if (!active) return;
        set({ item, path });
        if (["queued", "running"].includes(item.execution_status))
          timer = setTimeout(refresh, 1000);
      } catch (e) {
        if (active) set({ error: e.message, path });
      }
    }
    refresh();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [path, revision]);
  return state.path === path ? state : {};
}

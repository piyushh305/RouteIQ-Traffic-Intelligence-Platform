import { useEffect, useState } from "react";

export function useTheme() {
  const [dark, setDark] = useState<boolean>(() => {
    if (typeof window === "undefined") return false;
    return localStorage.getItem("routeiq-theme") === "dark";
  });

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add("dark");
      localStorage.setItem("routeiq-theme", "dark");
    } else {
      root.classList.remove("dark");
      localStorage.setItem("routeiq-theme", "light");
    }
  }, [dark]);

  return { dark, toggleTheme: () => setDark((d) => !d) };
}

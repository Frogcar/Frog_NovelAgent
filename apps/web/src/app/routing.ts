import { useEffect, useState } from "react";

const LAST_ROUTE_STORAGE_KEY = "novel-agent:last-route";

export type AppRoute =
  | { page: "home" }
  | { page: "projects" }
  | { page: "dashboard"; projectId: string }
  | { page: "conversations"; projectId: string; conversationId?: string }
  | { page: "planning"; projectId: string }
  | { page: "stage_dashboard"; projectId: string; stageId: string }
  | { page: "stage_conversations"; projectId: string; stageId: string; conversationId?: string }
  | { page: "stage_backgrounds"; projectId: string; stageId: string }
  | { page: "stage_planning"; projectId: string; stageId: string }
  | { page: "stage_writing"; projectId: string; stageId: string }
  | { page: "skills" }
  | { page: "data_tools" }
  | { page: "support" }
  | { page: "settings" };

export function parseHashRoute(hash: string): AppRoute {
  const segments = hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  if (segments[0] === "projects" && segments[1] && segments[2] === "stages" && segments[3]) {
    const base = { projectId: decodeURIComponent(segments[1]), stageId: decodeURIComponent(segments[3]) };
    if (segments[4] === "conversations") {
      return {
        page: "stage_conversations",
        ...base,
        conversationId: segments[5] ? decodeURIComponent(segments[5]) : undefined,
      };
    }
    if (segments[4] === "backgrounds") return { page: "stage_backgrounds", ...base };
    if (segments[4] === "planning") return { page: "stage_planning", ...base };
    if (segments[4] === "writing") return { page: "stage_writing", ...base };
    return { page: "stage_dashboard", ...base };
  }
  if (segments[0] === "projects" && segments[1] && segments[2] === "conversations") {
    return {
      page: "conversations",
      projectId: decodeURIComponent(segments[1]),
      conversationId: segments[3] ? decodeURIComponent(segments[3]) : undefined,
    };
  }
  if (segments[0] === "projects" && segments[1] && segments[2] === "extractions") {
    return { page: "conversations", projectId: decodeURIComponent(segments[1]) };
  }
  if (segments[0] === "projects" && segments[1] && segments[2] === "planning")
    return { page: "planning", projectId: decodeURIComponent(segments[1]) };
  if (segments[0] === "projects" && segments[1] && segments[2] === "story-planning")
    return { page: "dashboard", projectId: decodeURIComponent(segments[1]) };
  if (segments[0] === "projects" && segments[1] && segments[2] === "writing")
    return { page: "dashboard", projectId: decodeURIComponent(segments[1]) };
  if (segments[0] === "projects" && segments[1]) {
    return { page: "dashboard", projectId: decodeURIComponent(segments[1]) };
  }
  if (segments[0] === "projects") return { page: "projects" };
  if (segments[0] === "skills") return { page: "skills" };
  if (segments[0] === "data-tools") return { page: "data_tools" };
  if (segments[0] === "support") return { page: "support" };
  if (segments[0] === "settings") return { page: "settings" };
  return { page: "home" };
}

export function routeToHash(route: AppRoute): string {
  if (
    route.page === "stage_dashboard" ||
    route.page === "stage_conversations" ||
    route.page === "stage_backgrounds" ||
    route.page === "stage_planning" ||
    route.page === "stage_writing"
  ) {
    const base = `#/projects/${encodeURIComponent(route.projectId)}/stages/${encodeURIComponent(route.stageId)}`;
    if (route.page === "stage_conversations") {
      const path = `${base}/conversations`;
      return route.conversationId ? `${path}/${encodeURIComponent(route.conversationId)}` : path;
    }
    if (route.page === "stage_backgrounds") return `${base}/backgrounds`;
    if (route.page === "stage_planning") return `${base}/planning`;
    if (route.page === "stage_writing") return `${base}/writing`;
    return base;
  }
  if (route.page === "conversations") {
    const base = `#/projects/${encodeURIComponent(route.projectId)}/conversations`;
    return route.conversationId ? `${base}/${encodeURIComponent(route.conversationId)}` : base;
  }
  if (route.page === "planning") return `#/projects/${encodeURIComponent(route.projectId)}/planning`;
  if (route.page === "dashboard") return `#/projects/${encodeURIComponent(route.projectId)}`;
  if (route.page === "projects") return "#/projects";
  if (route.page === "skills") return "#/skills";
  if (route.page === "data_tools") return "#/data-tools";
  if (route.page === "support") return "#/support";
  if (route.page === "settings") return "#/settings";
  return "#/home";
}

export function resolveInitialRoute(hash: string, storedHash: string | null): AppRoute {
  return parseHashRoute(hash || storedHash || "#/home");
}

export function useHashRoute() {
  const [route, setRoute] = useState<AppRoute>(() =>
    resolveInitialRoute(window.location.hash, window.localStorage.getItem(LAST_ROUTE_STORAGE_KEY)),
  );

  useEffect(() => {
    if (!window.location.hash) {
      window.history.replaceState(null, "", routeToHash(route));
    }
    window.localStorage.setItem(LAST_ROUTE_STORAGE_KEY, routeToHash(route));
    const handleHashChange = () => {
      const nextRoute = parseHashRoute(window.location.hash);
      window.localStorage.setItem(LAST_ROUTE_STORAGE_KEY, routeToHash(nextRoute));
      setRoute(nextRoute);
    };
    window.addEventListener("hashchange", handleHashChange);
    return () => window.removeEventListener("hashchange", handleHashChange);
  }, [route]);

  function navigate(nextRoute: AppRoute) {
    if (window.novelUnsavedGuard && !window.novelUnsavedGuard()) return;
    const nextHash = routeToHash(nextRoute);
    window.localStorage.setItem(LAST_ROUTE_STORAGE_KEY, nextHash);
    if (window.location.hash === nextHash) {
      setRoute(nextRoute);
    } else {
      window.location.hash = nextHash;
    }
  }

  return { navigate, route };
}

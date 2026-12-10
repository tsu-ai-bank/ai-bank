import type { RouteObject } from "react-router-dom";
import { NotFoundPage } from "@/pages/not-found";
import { ROUTES } from "@/shared/config";
import { HomePage } from "@/pages/home-page";

const publicRoutes: RouteObject[] = [
  {
    path: ROUTES.Home,
    element: <HomePage />,
  },
];

const adminRoutes: RouteObject[] = [];

export const appRoutes: RouteObject[] = [
  ...publicRoutes,
  ...adminRoutes,
  {
    path: "*",
    element: <NotFoundPage />,
  },
];

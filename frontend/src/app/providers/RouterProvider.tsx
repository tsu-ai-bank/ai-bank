import { createBrowserRouter, RouterProvider as ReactRouterProvider } from "react-router-dom";
import { appRoutes } from "../routes/routes";

const router = createBrowserRouter(appRoutes);

export function RouterProvider() {
  return <ReactRouterProvider router={router} />;
}

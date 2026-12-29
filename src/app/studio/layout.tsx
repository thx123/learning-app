import type { ReactNode } from "react";
import { SiteNav } from "../site-nav";

export default function StudioLayout({ children }: { children: ReactNode }) {
  return (
    <div className="studio">
      <SiteNav />
      {children}
    </div>
  );
}

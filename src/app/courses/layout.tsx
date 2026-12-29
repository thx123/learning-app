import type { ReactNode } from "react";
import { SiteNav } from "../site-nav";

export default function CoursesLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <SiteNav />
      {children}
    </>
  );
}

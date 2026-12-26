import { useEffect, useRef, type ReactNode } from "react";

/** A members' page. Moving to it names it in the browser tab and puts the reader at its heading. */
export function Page({ title, children }: { title: string; children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = `${title} - Lantern Durham`;
    heading.current?.focus();
    window.scrollTo(0, 0);
    return () => { document.title = "Lantern Durham"; };
  }, [title]);
  return <section className="band page"><div className="in"><h2 ref={heading} tabIndex={-1}>{title}</h2>{children}</div></section>;
}

export const Problem = ({ text }: { text: string }) => <div role="alert">{text && <p className="problem">{text}</p>}</div>;

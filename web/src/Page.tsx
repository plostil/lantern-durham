import { useEffect, useRef, type ReactNode } from "react";

/** Any page but the map and table. Moving to it names it in the browser tab and puts the reader at its heading. */
export function Page({ title, id, children }: { title: string; id?: string; children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = `${title} - Lantern Durham`;
    heading.current?.focus();
    window.scrollTo(0, 0);
    return () => { document.title = "Lantern Durham"; };
  }, [title]);
  return <section className="band page" aria-labelledby={id}><div className="in"><h2 id={id} ref={heading} tabIndex={-1}>{title}</h2>{children}</div></section>;
}

export const Problem = ({ text }: { text: string }) => <div role="alert">{text && <p className="problem">{text}</p>}</div>;

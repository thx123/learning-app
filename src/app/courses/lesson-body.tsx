import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

// Draws a lesson's Markdown, for learners and in the studio's preview. HTML in it is shown as text.
// Images are left out, because one from another site would tell that site who is reading.
export function LessonBody({ text }: { text: string }) {
  return (
    <article>
      <Markdown remarkPlugins={[remarkGfm]} disallowedElements={["img"]}>
        {text}
      </Markdown>
    </article>
  );
}

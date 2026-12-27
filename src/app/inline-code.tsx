// The lab's text marks code with backticks. This draws it as code.
export function InlineCode({ text }: { text: string }) {
  return text.split("`").map((part, index) => (index % 2 ? <code key={index}>{part}</code> : part));
}

type Props = { problem: string; isChanged: boolean; wasSaved: boolean; onRetry: () => void };

export function SaveStatus({ problem, isChanged, wasSaved, onRetry }: Props) {
  return (
    <div className="row status" data-problem={!!problem || undefined}>
      <p role="status">{problem || (isChanged ? "Saving…" : wasSaved ? "Saved" : "")}</p>
      {problem && isChanged && (
        <button type="button" className="quiet" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

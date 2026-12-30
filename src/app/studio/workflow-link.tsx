// Temporal has no sign-in, so only `make dev` says where it is. A deployed copy shows nothing.
export const temporalUi = () => process.env.TEMPORAL_UI;

export function WorkflowLink({ id }: { id: string }) {
  return (
    <a href={`${temporalUi()}/namespaces/default/workflows/${encodeURIComponent(id)}`} target="_blank" rel="noreferrer">
      See it in Temporal
    </a>
  );
}

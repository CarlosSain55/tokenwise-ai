import type { ModelInfo } from "@/lib/models";

const PROVIDERS: Record<ModelInfo["provider"], string> = {
  openai: "OpenAI / GitHub Copilot (counted locally)",
  anthropic: "Anthropic Claude (exact count via Anthropic API)",
};

function unavailableReason(model: ModelInfo, signedIn: boolean): string | null {
  if (model.requires_login && !signedIn) return "sign in to use";
  return null;
}

/** `<option>`s grouped by provider. Unusable models are shown but disabled. */
export function ModelOptions({
  models,
  signedIn = false,
}: {
  models: ModelInfo[];
  signedIn?: boolean;
}) {
  const groups = Object.keys(PROVIDERS) as ModelInfo["provider"][];
  return (
    <>
      {groups.map((provider) => {
        // Models the server cannot count (e.g. Claude without an API key) are hidden,
        // so a free setup never shows options that need a paid key.
        const items = models.filter(
          (model) => model.provider === provider && model.available,
        );
        if (!items.length) return null;
        return (
          <optgroup key={provider} label={PROVIDERS[provider]}>
            {items.map((model) => {
              const reason = unavailableReason(model, signedIn);
              return (
                <option
                  key={model.id}
                  value={model.id}
                  disabled={reason !== null}
                  title={model.note}
                >
                  {model.label}
                  {reason ? ` — ${reason}` : ""}
                </option>
              );
            })}
          </optgroup>
        );
      })}
    </>
  );
}

/** Notice shown when the chosen model is counted by a remote API. */
export function RemoteCountingNote({ model }: { model?: ModelInfo }) {
  if (!model || model.counting !== "remote") return null;
  return <p className="field-hint remote-note">{model.note}</p>;
}

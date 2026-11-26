import type { ModelInfo } from "@/lib/models";

const PROVIDERS: Record<ModelInfo["provider"], string> = {
  openai: "OpenAI / GitHub Copilot (counted locally)",
  anthropic: "Anthropic Claude (exact count via Anthropic API)",
};

/** `<option>`s grouped by provider. Unavailable models are shown but disabled. */
export function ModelOptions({ models }: { models: ModelInfo[] }) {
  const groups = Object.keys(PROVIDERS) as ModelInfo["provider"][];
  return (
    <>
      {groups.map((provider) => {
        const items = models.filter((model) => model.provider === provider);
        if (!items.length) return null;
        return (
          <optgroup key={provider} label={PROVIDERS[provider]}>
            {items.map((model) => (
              <option
                key={model.id}
                value={model.id}
                disabled={!model.available}
                title={model.note}
              >
                {model.label}
                {model.available ? "" : " — needs API key"}
              </option>
            ))}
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

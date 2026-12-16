<template>
  <article class="card-surface overflow-hidden rounded-2xl">
    <header class="border-b border-black/8 px-5 py-4">
      <p class="font-mono text-[10px] uppercase tracking-widest text-accent">{{ t("mcp.eyebrow") }}</p>
      <h2 class="font-display text-base font-semibold text-text">{{ t("mcp.title") }}</h2>
      <p class="mt-1 max-w-3xl text-sm text-muted">{{ t("mcp.description") }}</p>
    </header>

    <div class="space-y-5 px-5 py-4">
      <section class="space-y-2">
        <h3 class="text-sm font-semibold text-text">{{ t("mcp.step_connect") }}</h3>
        <div class="flex flex-wrap gap-1.5">
          <button
            v-for="client in clients"
            :key="client.id"
            type="button"
            :aria-pressed="client.id === selectedId"
            :class="[
              'rounded-full border px-3 py-1 text-xs font-semibold transition',
              client.id === selectedId
                ? 'border-accent bg-accent text-white'
                : 'border-black/10 bg-white/70 text-muted hover:border-accent/30 hover:text-accent'
            ]"
            @click="selectedId = client.id"
          >
            {{ client.label }}
          </button>
        </div>
        <div class="flex items-start gap-2 rounded-xl border border-black/10 bg-white/70 p-3">
          <code class="min-w-0 flex-1 select-all break-all font-mono text-xs leading-relaxed text-text">{{ selected.snippet }}</code>
          <button type="button" :class="copyButtonClass" @click="copy('connect', selected.snippet)">
            {{ copyLabel("connect") }}
          </button>
        </div>
        <p v-if="selected.hint" class="text-xs text-muted">{{ selected.hint }}</p>
      </section>

      <section class="space-y-2">
        <h3 class="text-sm font-semibold text-text">{{ t("mcp.step_ask") }}</h3>
        <div v-if="prompt" class="flex items-start gap-2 rounded-xl border border-black/10 bg-white/70 p-3">
          <p class="min-w-0 flex-1 select-all whitespace-pre-line break-words text-xs leading-relaxed text-text">{{ prompt }}</p>
          <button type="button" :class="copyButtonClass" @click="copy('prompt', prompt)">
            {{ copyLabel("prompt") }}
          </button>
        </div>
        <p v-else class="text-xs text-muted">{{ t("mcp.teams_missing") }}</p>
      </section>

      <p v-if="copyFailed" role="alert" class="text-xs text-red-600">{{ t("mcp.copy_failed") }}</p>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { t } from "@/i18n";
import type { Pokemon } from "@/types";

const props = defineProps<{ myTeam: Pokemon[]; oppTeam: Pokemon[] }>();

type ClientId = "claude" | "codex" | "other";
type CopyTarget = "connect" | "prompt";

const COPIED_FEEDBACK_MS = 2000;
const mcpUrl = `${window.location.origin}/mcp`;
const copyButtonClass =
  "shrink-0 rounded-lg bg-accent/10 px-2.5 py-1 text-xs font-semibold text-accent transition hover:bg-accent/20";

const clients = computed<{ id: ClientId; label: string; snippet: string; hint?: string }[]>(() => [
  { id: "claude", label: "Claude Code", snippet: `claude mcp add --transport http surskit ${mcpUrl}` },
  { id: "codex", label: "Codex", snippet: `codex mcp add surskit --url ${mcpUrl}` },
  { id: "other", label: t("mcp.other_client"), snippet: mcpUrl, hint: t("mcp.other_hint") },
]);
const selectedId = ref<ClientId>("claude");
const selected = computed(() => clients.value.find((client) => client.id === selectedId.value) ?? clients.value[0]);

const names = (team: Pokemon[]) => team.map((pokemon) => pokemon.name).join(", ");
const prompt = computed(() =>
  props.myTeam.length && props.oppTeam.length
    ? t("mcp.prompt", { my: names(props.myTeam), opp: names(props.oppTeam) })
    : ""
);

const copied = ref<CopyTarget | null>(null);
const copyFailed = ref(false);

function copyLabel(target: CopyTarget): string {
  return copied.value === target ? t("mcp.copied") : t("mcp.copy");
}

async function copy(target: CopyTarget, text: string) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    copyFailed.value = true;
    return;
  }
  copyFailed.value = false;
  copied.value = target;
  setTimeout(() => {
    if (copied.value === target) copied.value = null;
  }, COPIED_FEEDBACK_MS);
}
</script>

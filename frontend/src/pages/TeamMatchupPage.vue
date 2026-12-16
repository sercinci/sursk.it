<template>
  <div class="mx-auto max-w-5xl space-y-5 px-0 py-6 sm:px-4">

    <!-- Header -->
    <header class="space-y-1">
      <p class="font-mono text-xs uppercase tracking-widest text-accent">{{ t("team.eyebrow") }}</p>
      <h1 class="font-display text-3xl font-bold text-text">{{ t("team.title") }}</h1>
      <p class="text-sm text-muted">{{ t("team.subtitle") }}</p>
    </header>

    <!-- Team Builder -->
    <div class="relative z-10 grid grid-cols-1 gap-4 md:grid-cols-2">

      <!-- ── My Team ── -->
      <div class="card-surface rounded-2xl p-3 space-y-3 sm:p-4">
        <div class="flex items-center gap-2">
          <span class="h-2 w-2 rounded-full bg-sky-500" />
          <h2 class="flex-1 font-display text-base font-semibold text-sky-700">{{ t("team.my_team") }}</h2>
          <span class="font-mono text-xs text-muted">{{ myTeamIds.length }} Pokémon</span>
          <RouterLink
            v-if="myTeamIds.length > 0"
            :to="{ name: 'team-save', query: createTeamSaveQuery('my') }"
            class="rounded-full bg-accent/10 px-2.5 py-1 text-xs font-semibold text-accent transition hover:bg-accent/20"
          >
            {{ t("team.stored.save_current") }}
          </RouterLink>
          <button
            v-else
            type="button"
            class="cursor-not-allowed rounded-full bg-black/5 px-2.5 py-1 text-xs font-semibold text-muted/60"
            disabled
          >
            {{ t("team.stored.save_current") }}
          </button>
          <button
            v-if="myTeamIds.length > 0"
            class="rounded-full px-2 py-0.5 text-xs text-muted transition hover:text-red-500"
            @click="clearMyTeam"
          >{{ t("team.clear") }}</button>
        </div>

        <div v-if="myTeamIds.length > 0" class="space-y-1.5">
          <div
            v-for="(_, i) in myTeamIds"
            :key="`my-${i}`"
            class="flex items-center gap-2.5 rounded-xl border border-black/8 bg-white/60 px-3 py-2"
          >
            <template v-if="mySlotData[i].isPending">
              <div class="h-9 w-9 shrink-0 animate-pulse rounded-lg bg-black/10" />
              <div class="flex-1 animate-pulse space-y-1.5">
                <div class="h-2.5 w-20 rounded bg-black/10" />
                <div class="h-2.5 w-14 rounded bg-black/10" />
              </div>
            </template>
            <template v-else-if="mySlotData[i]?.pokemon">
              <RouterLink
                :to="`/pokemon/${mySlotData[i].pokemon!.id}`"
                class="flex min-w-0 flex-1 items-center gap-2.5 transition hover:opacity-75"
              >
                <img
                  :src="mySlotData[i].pokemon!.sprites?.official_artwork ?? mySlotData[i].pokemon!.sprites?.front_default ?? ''"
                  :alt="mySlotData[i].pokemon!.name"
                  class="h-9 w-9 shrink-0 object-contain"
                />
                <div class="min-w-0 flex-1">
                  <p class="truncate text-sm font-medium capitalize text-text">{{ mySlotData[i].pokemon!.name }}</p>
                  <div class="mt-0.5 flex flex-wrap gap-1">
                    <TypeEffectivenessBadge
                      v-for="type in mySlotData[i].pokemon!.types"
                      :key="type"
                      :type="type"
                      mode="pokemon"
                      badge-class="px-1.5 py-0.5 text-[9px] font-semibold uppercase"
                      :focusable="false"
                    />
                  </div>
                  <div class="mt-0.5 flex flex-wrap gap-1">
                    <span
                      v-for="ability in mySlotData[i].pokemon!.abilities"
                      :key="ability.name"
                      :title="ability.description"
                      class="cursor-help rounded border border-violet-200 bg-violet-50 px-1.5 py-0.5 text-[9px] font-medium capitalize text-violet-700"
                    >{{ (ability.display_name ?? ability.name).replace(/-/g, ' ') }}</span>
                  </div>
                </div>
              </RouterLink>
            </template>
            <button
              class="ml-auto shrink-0 rounded-full p-1 text-muted transition hover:bg-red-50 hover:text-red-500"
              @click="removeFromMyTeam(i)"
            >
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" class="h-3.5 w-3.5" aria-hidden="true">
                <path d="M18 6L6 18M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>

        <div class="relative">
          <input
            v-model="searchMy"
            type="text"
            :placeholder="t('team.search_placeholder')"
            class="w-full rounded-xl border border-accent/20 bg-white/80 px-3 py-2 text-sm text-text outline-none placeholder:text-muted/50 focus:border-accent/50 focus:ring-1 focus:ring-accent/20"
            @focus="showDropMy = true"
            @input="showDropMy = true"
            @blur="onBlurMy"
          />
          <div
            v-if="showDropMy && searchResultsMy.length > 0"
            class="absolute left-0 right-0 top-full z-50 mt-1 max-h-52 overflow-y-auto rounded-xl border border-accent/15 bg-white shadow-lg"
          >
            <button
              v-for="p in searchResultsMy"
              :key="p.id"
              class="flex w-full items-center gap-2 px-3 py-2 text-left transition hover:bg-accent/10 disabled:!cursor-not-allowed disabled:opacity-40"
              :disabled="myTeamIds.includes(p.id)"
              @mousedown.prevent="selectMy(p)"
            >
              <img v-if="p.sprite" :src="p.sprite" :alt="p.name" class="h-7 w-7 shrink-0 object-contain" />
              <div v-else class="h-7 w-7 shrink-0 rounded bg-black/5" />
              <span class="shrink-0 font-mono text-xs text-muted">#{{ formatId(p.id) }}</span>
              <span class="min-w-0 truncate text-sm font-medium capitalize">{{ p.name }}</span>
              <div class="ml-auto flex shrink-0 gap-1">
                <TypeEffectivenessBadge
                  v-for="type in p.types"
                  :key="type"
                  :type="type"
                  mode="pokemon"
                  badge-class="px-1.5 py-0.5 text-[9px] font-semibold uppercase"
                  :focusable="false"
                />
              </div>
            </button>
          </div>
        </div>
      </div>

      <!-- ── Opponent Team ── -->
      <div class="card-surface rounded-2xl p-3 space-y-3 sm:p-4">
        <div class="flex items-center gap-2">
          <span class="h-2 w-2 rounded-full bg-amber-500" />
          <h2 class="flex-1 font-display text-base font-semibold text-amber-700">{{ t("team.opp_team") }}</h2>
          <span class="font-mono text-xs text-muted">{{ oppTeamIds.length }} Pokémon</span>
          <RouterLink
            v-if="oppTeamIds.length > 0"
            :to="{ name: 'team-save', query: createTeamSaveQuery('opp') }"
            class="rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-700 transition hover:bg-amber-200"
          >
            {{ t("team.stored.save_current") }}
          </RouterLink>
          <button
            v-else
            type="button"
            class="cursor-not-allowed rounded-full bg-black/5 px-2.5 py-1 text-xs font-semibold text-muted/60"
            disabled
          >
            {{ t("team.stored.save_current") }}
          </button>
          <button
            v-if="oppTeamIds.length > 0"
            class="rounded-full px-2 py-0.5 text-xs text-muted transition hover:text-red-500"
            @click="clearOppTeam"
          >{{ t("team.clear") }}</button>
        </div>

        <div v-if="oppTeamIds.length > 0" class="space-y-1.5">
          <div
            v-for="(_, i) in oppTeamIds"
            :key="`opp-${i}`"
            class="flex items-center gap-2.5 rounded-xl border border-black/8 bg-white/60 px-3 py-2"
          >
            <template v-if="oppSlotData[i].isPending">
              <div class="h-9 w-9 shrink-0 animate-pulse rounded-lg bg-black/10" />
              <div class="flex-1 animate-pulse space-y-1.5">
                <div class="h-2.5 w-20 rounded bg-black/10" />
                <div class="h-2.5 w-14 rounded bg-black/10" />
              </div>
            </template>
            <template v-else-if="oppSlotData[i]?.pokemon">
              <RouterLink
                :to="`/pokemon/${oppSlotData[i].pokemon!.id}`"
                class="flex min-w-0 flex-1 items-center gap-2.5 transition hover:opacity-75"
              >
                <img
                  :src="oppSlotData[i].pokemon!.sprites?.official_artwork ?? oppSlotData[i].pokemon!.sprites?.front_default ?? ''"
                  :alt="oppSlotData[i].pokemon!.name"
                  class="h-9 w-9 shrink-0 object-contain"
                />
                <div class="min-w-0 flex-1">
                  <p class="truncate text-sm font-medium capitalize text-text">{{ oppSlotData[i].pokemon!.name }}</p>
                  <div class="mt-0.5 flex flex-wrap gap-1">
                    <TypeEffectivenessBadge
                      v-for="type in oppSlotData[i].pokemon!.types"
                      :key="type"
                      :type="type"
                      mode="pokemon"
                      badge-class="px-1.5 py-0.5 text-[9px] font-semibold uppercase"
                      :focusable="false"
                    />
                  </div>
                  <div class="mt-0.5 flex flex-wrap gap-1">
                    <span
                      v-for="ability in oppSlotData[i].pokemon!.abilities"
                      :key="ability.name"
                      :title="ability.description"
                      class="cursor-help rounded border border-violet-200 bg-violet-50 px-1.5 py-0.5 text-[9px] font-medium capitalize text-violet-700"
                    >{{ (ability.display_name ?? ability.name).replace(/-/g, ' ') }}</span>
                  </div>
                </div>
              </RouterLink>
            </template>
            <button
              class="ml-auto shrink-0 rounded-full p-1 text-muted transition hover:bg-red-50 hover:text-red-500"
              @click="removeFromOppTeam(i)"
            >
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" class="h-3.5 w-3.5" aria-hidden="true">
                <path d="M18 6L6 18M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>

        <div class="relative">
          <input
            v-model="searchOpp"
            type="text"
            :placeholder="t('team.search_placeholder')"
            class="w-full rounded-xl border border-accent/20 bg-white/80 px-3 py-2 text-sm text-text outline-none placeholder:text-muted/50 focus:border-accent/50 focus:ring-1 focus:ring-accent/20"
            @focus="showDropOpp = true"
            @input="showDropOpp = true"
            @blur="onBlurOpp"
          />
          <div
            v-if="showDropOpp && searchResultsOpp.length > 0"
            class="absolute left-0 right-0 top-full z-50 mt-1 max-h-52 overflow-y-auto rounded-xl border border-accent/15 bg-white shadow-lg"
          >
            <button
              v-for="p in searchResultsOpp"
              :key="p.id"
              class="flex w-full items-center gap-2 px-3 py-2 text-left transition hover:bg-accent/10 disabled:!cursor-not-allowed disabled:opacity-40"
              :disabled="oppTeamIds.includes(p.id)"
              @mousedown.prevent="selectOpp(p)"
            >
              <img v-if="p.sprite" :src="p.sprite" :alt="p.name" class="h-7 w-7 shrink-0 object-contain" />
              <div v-else class="h-7 w-7 shrink-0 rounded bg-black/5" />
              <span class="shrink-0 font-mono text-xs text-muted">#{{ formatId(p.id) }}</span>
              <span class="min-w-0 truncate text-sm font-medium capitalize">{{ p.name }}</span>
              <div class="ml-auto flex shrink-0 gap-1">
                <TypeEffectivenessBadge
                  v-for="type in p.types"
                  :key="type"
                  :type="type"
                  mode="pokemon"
                  badge-class="px-1.5 py-0.5 text-[9px] font-semibold uppercase"
                  :focusable="false"
                />
              </div>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Stored teams -->
    <article v-if="storedTeams.length > 0" class="card-surface overflow-hidden rounded-2xl">
      <button
        type="button"
        class="flex w-full items-center gap-3 px-5 py-4 text-left transition hover:bg-black/[0.02]"
        :class="storedTeamsOpen ? 'border-b border-black/8' : ''"
        :aria-expanded="storedTeamsOpen"
        @click="storedTeamsOpen = !storedTeamsOpen"
      >
        <div class="min-w-0 flex-1">
          <p class="font-mono text-[10px] uppercase tracking-widest text-muted">{{ t("team.stored.eyebrow") }}</p>
          <h2 class="font-display text-base font-semibold text-text">{{ t("team.stored.title") }}</h2>
          <p class="mt-0.5 text-xs text-muted">{{ t("team.stored.load_subtitle") }}</p>
        </div>
        <svg
          xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"
          class="h-4 w-4 shrink-0 text-muted transition-transform duration-200"
          :class="storedTeamsOpen ? 'rotate-180' : ''"
          aria-hidden="true"
        ><path d="M6 9l6 6 6-6" /></svg>
      </button>
      <Transition
        enter-active-class="transition duration-200 ease-out"
        leave-active-class="transition duration-150 ease-in"
        enter-from-class="-translate-y-1 opacity-0"
        enter-to-class="translate-y-0 opacity-100"
        leave-from-class="translate-y-0 opacity-100"
        leave-to-class="-translate-y-1 opacity-0"
      >
        <div v-show="storedTeamsOpen" class="divide-y divide-black/8">
          <div
            v-for="team in storedTeams"
            :key="team.id"
            class="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:px-5"
          >
            <div class="min-w-0 flex-1">
              <p class="truncate font-display text-sm font-semibold text-text">{{ team.name }}</p>
              <div class="mt-1 flex flex-wrap items-center gap-2">
                <div class="flex shrink-0 -space-x-1.5">
                  <div
                    v-for="member in team.members"
                    :key="member.id"
                    class="flex h-7 w-7 items-center justify-center rounded-full border border-white bg-black/5"
                  >
                    <img
                      v-if="getStoredPokemon(member.pokemonId)"
                      :src="pokemonSprite(getStoredPokemon(member.pokemonId)!)"
                      :alt="getStoredPokemon(member.pokemonId)!.name"
                      class="h-full w-full rounded-full object-contain"
                    />
                    <span v-else class="font-mono text-[8px] text-muted">#{{ formatId(member.pokemonId) }}</span>
                  </div>
                </div>
                <span class="rounded-full border border-black/10 bg-white/70 px-2 py-0.5 font-mono text-[10px] text-muted">
                  {{ team.members.length }} Pokémon
                </span>
                <span class="min-w-0 truncate text-xs text-muted">
                  {{ storedTeamMemberNames(team) }}
                </span>
              </div>
            </div>

            <div class="flex flex-wrap items-center gap-2 sm:justify-end">
              <div
                class="inline-flex items-center overflow-hidden rounded-lg border border-black/10 bg-white/70 text-xs font-semibold"
                role="group"
                :aria-label="t('team.stored.load')"
              >
                <span class="border-r border-black/10 px-2 py-1.5 font-mono text-[9px] uppercase tracking-wide text-muted">
                  {{ t("team.stored.load") }}
                </span>
                <button
                  type="button"
                  class="px-2.5 py-1.5 text-sky-700 transition hover:bg-sky-50"
                  :aria-label="t('team.stored.load_as_my')"
                  :title="t('team.stored.load_as_my')"
                  @click="loadStoredTeamAsMy(team)"
                >
                  {{ t("team.stored.my_short") }}
                </button>
                <button
                  type="button"
                  class="border-l border-black/10 px-2.5 py-1.5 text-amber-700 transition hover:bg-amber-50"
                  :aria-label="t('team.stored.load_as_opp')"
                  :title="t('team.stored.load_as_opp')"
                  @click="loadStoredTeamAsOpponent(team)"
                >
                  {{ t("team.stored.opp_short") }}
                </button>
              </div>
              <RouterLink
                :to="{ name: 'team-save', query: { id: team.id } }"
                class="rounded-lg border border-black/10 bg-white/70 px-3 py-1.5 text-xs font-semibold text-muted transition hover:border-accent/30 hover:text-accent"
              >
                {{ t("team.stored.edit") }}
              </RouterLink>
            </div>
          </div>
        </div>
      </Transition>
    </article>

    <!-- Empty state -->
    <div v-if="myTeam.length === 0" class="card-surface rounded-2xl px-6 py-10 text-center text-sm text-muted">
      {{ t("team.empty_prompt") }}
    </div>

    <template v-else>

      <!-- ══ No opponent yet: standalone weakness card ══ -->
      <template v-if="oppTeam.length === 0">
        <article class="card-surface overflow-hidden rounded-2xl">
          <div class="border-b border-black/8 px-5 py-3.5">
            <h2 class="font-display font-semibold text-text">{{ t("team.section.defensive") }}</h2>
            <p class="mt-0.5 text-xs text-muted">{{ t("team.section.defensive_desc") }}</p>
          </div>
          <div class="p-5 space-y-2">
            <p v-if="myDefenseExposure.length === 0" class="text-xs text-muted">{{ t("team.no_weaknesses") }}</p>
            <div v-for="entry in myDefenseExposure" :key="entry.type" class="flex items-center gap-2">
              <span :style="getTypeChipStyle(entry.type)" class="w-20 shrink-0 rounded-full border px-2 py-0.5 text-center text-[10px] font-semibold uppercase tracking-wide">{{ labelType(entry.type) }}</span>
              <div class="relative h-2 flex-1 overflow-hidden rounded-full bg-black/8">
                <div class="h-full rounded-full bg-red-400 transition-all duration-300" :style="{ width: weakPct(entry.weakCount, entry.total) + '%' }" />
              </div>
              <span class="w-9 shrink-0 text-right font-mono text-xs font-bold text-red-600">{{ entry.weakCount }}/{{ entry.total }}</span>
            </div>
          </div>
        </article>
        <div class="card-surface rounded-2xl px-6 py-8 text-center text-sm text-muted">
          {{ t("team.no_opp_prompt") }}
        </div>
      </template>

      <!-- ══ Both teams: full matchup + stats ══ -->
      <template v-else>

        <article class="card-surface overflow-hidden rounded-2xl">
          <div class="border-b border-black/8 px-5 py-3.5">
            <h2 class="font-display font-semibold text-text">{{ t("team.section.matchup") }}</h2>
          </div>

          <div class="divide-y divide-black/8">

            <!-- ── Matrix 1: My STAB → Their Team ── -->
            <div class="p-3 sm:p-5">
              <div class="mb-3 flex flex-wrap items-center gap-2">
                <span class="h-2 w-2 rounded-full bg-sky-500" />
                <p class="font-display text-sm font-semibold text-sky-700">{{ t("team.my_team") }}</p>
                <span class="text-xs text-muted">{{ t("team.matrix.coverage_hint") }}</span>
              </div>
              <div class="team-matrix-scroll overflow-x-auto">
                <!-- Column headers: their Pokémon -->
                <div class="grid items-end gap-x-1 pb-3" :style="myGridStyle">
                  <div class="team-matrix-sticky-col" />
                  <RouterLink v-for="pkmn in oppTeam" :key="pkmn.id" :to="`/pokemon/${pkmn.id}`" class="flex flex-col items-center gap-0.5 overflow-hidden transition hover:opacity-75">
                    <img :src="pokemonSprite(pkmn)" :alt="pkmn.name" class="h-7 w-7 object-contain" />
                    <span class="w-full truncate text-center font-mono text-[9px] capitalize leading-tight text-muted">{{ pkmn.name }}</span>
                  </RouterLink>
                  <div class="pb-1 text-center font-mono text-[9px] uppercase tracking-wide text-muted">SE</div>
                </div>
                <!-- Rows: my STAB types -->
                <p v-if="myOffenseMatrix.length === 0" class="text-xs text-muted">{{ t("team.no_types") }}</p>
                <div
                  v-for="row in myOffenseMatrix"
                  :key="row.attackType"
                  class="mb-1 grid items-center gap-x-1"
                  :style="myGridStyle"
                >
                  <div class="team-matrix-sticky-col flex items-center gap-1">
                    <span :style="getTypeChipStyle(row.attackType)" class="min-w-0 flex-1 rounded-full border px-1.5 py-0.5 text-center text-[10px] font-semibold uppercase leading-tight">{{ labelType(row.attackType) }}</span>
                    <span :class="row.isStab ? 'bg-accent/15 text-accent' : 'opacity-0'" class="shrink-0 rounded px-1 py-0.5 font-mono text-[8px] font-bold">S</span>
                  </div>
                  <div v-for="cell in row.cells" :key="cell.pokemon.id" class="flex items-center justify-center py-0.5">
                    <span :class="['block w-full rounded border py-0.5 text-center font-mono text-[11px] font-bold leading-tight', cellClass(cell.multiplier)]">{{ formatMult(cell.multiplier) }}</span>
                  </div>
                  <div class="flex items-center gap-1 pl-2">
                    <div class="h-1.5 flex-1 overflow-hidden rounded-full bg-black/8">
                      <div class="h-full rounded-full bg-green-500 transition-all duration-300" :style="{ width: weakPct(row.hitCount, row.cells.length) + '%' }" />
                    </div>
                    <span class="w-4 shrink-0 text-right font-mono text-[10px] text-muted">{{ row.hitCount }}</span>
                  </div>
                </div>
              </div>
            </div>

            <!-- ── Matrix 2: Their STAB → My Team ── -->
            <div class="p-3 sm:p-5">
              <div class="mb-3 flex flex-wrap items-center gap-2">
                <span class="h-2 w-2 rounded-full bg-amber-500" />
                <p class="font-display text-sm font-semibold text-amber-700">{{ t("team.opp_team") }}</p>
                <span class="text-xs text-muted">{{ t("team.matrix.threats_hint") }}</span>
              </div>
              <div class="team-matrix-scroll overflow-x-auto">
                <!-- Column headers: my Pokémon -->
                <div class="grid items-end gap-x-1 pb-3" :style="oppGridStyle">
                  <div class="team-matrix-sticky-col" />
                  <RouterLink v-for="pkmn in myTeam" :key="pkmn.id" :to="`/pokemon/${pkmn.id}`" class="flex flex-col items-center gap-0.5 overflow-hidden transition hover:opacity-75">
                    <img :src="pokemonSprite(pkmn)" :alt="pkmn.name" class="h-7 w-7 object-contain" />
                    <span class="w-full truncate text-center font-mono text-[9px] capitalize leading-tight text-muted">{{ pkmn.name }}</span>
                  </RouterLink>
                  <div class="pb-1 text-center font-mono text-[9px] uppercase tracking-wide text-muted">SE</div>
                </div>
                <!-- Rows: their STAB types -->
                <p v-if="oppOffenseMatrix.length === 0" class="text-xs text-muted">{{ t("team.no_types") }}</p>
                <div
                  v-for="row in oppOffenseMatrix"
                  :key="row.attackType"
                  class="mb-1 grid items-center gap-x-1"
                  :style="oppGridStyle"
                >
                  <div class="team-matrix-sticky-col flex items-center gap-1">
                    <span :style="getTypeChipStyle(row.attackType)" class="min-w-0 flex-1 rounded-full border px-1.5 py-0.5 text-center text-[10px] font-semibold uppercase leading-tight">{{ labelType(row.attackType) }}</span>
                    <span :class="row.isStab ? 'bg-accent/15 text-accent' : 'opacity-0'" class="shrink-0 rounded px-1 py-0.5 font-mono text-[8px] font-bold">S</span>
                  </div>
                  <div v-for="cell in row.cells" :key="cell.pokemon.id" class="flex items-center justify-center py-0.5">
                    <span :class="['block w-full rounded border py-0.5 text-center font-mono text-[11px] font-bold leading-tight', cellClass(cell.multiplier)]">{{ formatMult(cell.multiplier) }}</span>
                  </div>
                  <div class="flex items-center gap-1 pl-2">
                    <div class="h-1.5 flex-1 overflow-hidden rounded-full bg-black/8">
                      <div class="h-full rounded-full bg-red-400 transition-all duration-300" :style="{ width: weakPct(row.hitCount, row.cells.length) + '%' }" />
                    </div>
                    <span class="w-4 shrink-0 text-right font-mono text-[10px] text-muted">{{ row.hitCount }}</span>
                  </div>
                </div>
              </div>
            </div>

          </div>
        </article>

        <!-- ══ Stat Comparison (collapsible) ══ -->
        <article class="card-surface overflow-hidden rounded-2xl">
          <button
            type="button"
            class="flex w-full items-center gap-3 px-5 py-3.5 text-left transition hover:bg-black/[0.02]"
            :class="statsOpen ? 'border-b border-black/8' : ''"
            @click="statsOpen = !statsOpen"
          >
            <h2 class="flex-1 font-display font-semibold text-text">{{ t("team.section.stats") }}</h2>
            <svg
              xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"
              class="h-4 w-4 shrink-0 text-muted transition-transform duration-200"
              :class="statsOpen ? 'rotate-180' : ''"
              aria-hidden="true"
            ><path d="M6 9l6 6 6-6" /></svg>
          </button>
          <Transition
            enter-active-class="transition-all duration-200 ease-out overflow-hidden"
            leave-active-class="transition-all duration-150 ease-in overflow-hidden"
            enter-from-class="max-h-0 opacity-0"
            enter-to-class="max-h-[600px] opacity-100"
            leave-from-class="max-h-[600px] opacity-100"
            leave-to-class="max-h-0 opacity-0"
          >
            <div v-show="statsOpen" class="p-5">
              <div class="mb-3 grid grid-cols-[1fr_48px_1fr] items-center gap-2">
                <p class="truncate text-right font-mono text-xs font-bold text-sky-600">{{ t("team.my_team") }}</p>
                <div />
                <p class="truncate font-mono text-xs font-bold text-amber-600">{{ t("team.opp_team") }}</p>
              </div>
              <div class="space-y-1.5">
                <div
                  v-for="row in statRows"
                  :key="row.stat"
                  class="grid grid-cols-[1fr_48px_1fr] items-center gap-2"
                >
                  <div class="flex items-center justify-end gap-2">
                    <span :class="['w-8 text-right font-mono text-sm font-bold', row.aWins ? 'text-sky-600' : 'text-slate-300']">{{ row.a }}</span>
                    <div class="h-2 flex-1 overflow-hidden rounded-full bg-black/8">
                      <div class="ml-auto h-full rounded-full bg-sky-500 transition-all duration-300" :style="{ width: statBarPct(row.a) + '%' }" />
                    </div>
                  </div>
                  <div class="text-center">
                    <span class="font-mono text-[11px] font-bold uppercase text-muted">{{ labelStatShort(row.stat) }}</span>
                  </div>
                  <div class="flex items-center gap-2">
                    <div class="h-2 flex-1 overflow-hidden rounded-full bg-black/8">
                      <div class="h-full rounded-full bg-amber-400 transition-all duration-300" :style="{ width: statBarPct(row.b) + '%' }" />
                    </div>
                    <span :class="['w-8 font-mono text-sm font-bold', row.bWins ? 'text-amber-600' : 'text-slate-300']">{{ row.b }}</span>
                  </div>
                </div>
              </div>
              <p class="mt-3 text-center text-[10px] text-muted">{{ t("team.stats_avg_note") }}</p>
            </div>
          </Transition>
        </article>

        <!-- ══ Speed Tiers ══ -->
        <article class="card-surface overflow-hidden rounded-2xl">
          <button
            type="button"
            class="flex w-full items-center gap-3 px-5 py-3.5 text-left transition hover:bg-black/[0.02]"
            :class="speedOpen ? 'border-b border-black/8' : ''"
            @click="speedOpen = !speedOpen"
          >
            <h2 class="flex-1 font-display font-semibold text-text">{{ t("team.section.speed") }}</h2>
            <svg
              xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"
              class="h-4 w-4 shrink-0 text-muted transition-transform duration-200"
              :class="speedOpen ? 'rotate-180' : ''"
              aria-hidden="true"
            ><path d="M6 9l6 6 6-6" /></svg>
          </button>
          <Transition
            enter-active-class="transition-all duration-200 ease-out overflow-hidden"
            leave-active-class="transition-all duration-150 ease-in overflow-hidden"
            enter-from-class="max-h-0 opacity-0"
            enter-to-class="max-h-[800px] opacity-100"
            leave-from-class="max-h-[800px] opacity-100"
            leave-to-class="max-h-0 opacity-0"
          >
            <div v-show="speedOpen" class="p-4">
              <div class="space-y-0.5">
                <div
                  v-for="(entry, i) in speedTierList"
                  :key="`${entry.team}-${entry.pokemon.id}`"
                  class="flex items-center gap-2.5 rounded-lg px-1 py-1"
                >
                  <span class="w-4 shrink-0 text-right font-mono text-[11px] text-muted">{{ i + 1 }}</span>
                  <div :class="['h-7 w-1 shrink-0 rounded-full', entry.team === 'my' ? 'bg-sky-400' : 'bg-amber-400']" />
                  <img
                    :src="entry.pokemon.sprites?.['official_artwork'] ?? entry.pokemon.sprites?.['front_default'] ?? ''"
                    :alt="entry.pokemon.name"
                    class="h-8 w-8 shrink-0 object-contain"
                  />
                  <div class="min-w-0 flex-1">
                    <span class="block truncate text-sm font-medium capitalize text-text">{{ entry.pokemon.name }}</span>
                    <div class="mt-0.5 flex flex-wrap gap-1">
                      <TypeEffectivenessBadge
                        v-for="type in entry.pokemon.types"
                        :key="type"
                        :type="type"
                        mode="pokemon"
                        badge-class="px-1.5 py-0.5 text-[9px] font-semibold uppercase"
                      />
                    </div>
                  </div>
                  <div class="shrink-0 text-right">
                    <p :class="['font-mono text-sm font-bold tabular-nums', entry.team === 'my' ? 'text-sky-600' : 'text-amber-600']">{{ (entry.pokemon.stats['speed'] ?? 0) + 52 }}</p>
                    <p class="font-mono text-[10px] text-muted tabular-nums">base {{ entry.pokemon.stats['speed'] ?? 0 }}</p>
                  </div>
                </div>
              </div>
              <p class="mt-3 text-center text-[10px] text-muted">{{ t("team.speed_tier_note") }}</p>
            </div>
          </Transition>
        </article>

      </template>

    </template>

    <McpConnectCard :my-team="myTeam" :opp-team="oppTeam" />

  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { useQuery, useQueries } from "@tanstack/vue-query";
import type { Pokemon, PokemonListItem } from "@/types";
import { fetchPokemon, fetchPokemonList } from "@/api/client";
import TypeEffectivenessBadge from "@/components/TypeEffectivenessBadge.vue";
import { t, labelType, labelStatShort, useLocale } from "@/i18n";
import { getTypeChipStyle } from "@/constants/pokemonTypes";
import { getAttackMultiplierForTypes } from "@/constants/typeEffectiveness";
import { useDebouncedValue } from "@/composables/useDebouncedValue";
import McpConnectCard from "@/components/McpConnectCard.vue";
import { STORED_TEAM_MAX_MEMBERS, loadStoredTeams, type StoredTeam } from "@/utils/localTeams";

const route = useRoute();
const router = useRouter();
const { locale } = useLocale();

const STAT_ORDER = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"];
const MAX_STAT = 200;
const MAX_POOL = STORED_TEAM_MAX_MEMBERS;
const ALL_TYPES = [
  "normal", "fighting", "flying", "poison", "ground", "rock",
  "bug", "ghost", "steel", "fire", "water", "grass",
  "electric", "psychic", "ice", "dragon", "dark"
];

// ── URL-driven team IDs ──────────────────────────────────────────────────────

function parseIds(raw: unknown): number[] {
  if (!raw || typeof raw !== "string") return [];
  return raw.split(",").map(Number).filter(n => Number.isFinite(n) && n > 0).slice(0, MAX_POOL);
}

const myTeamIds = computed<number[]>(() => parseIds(route.query.my));
const oppTeamIds = computed<number[]>(() => parseIds(route.query.opp));

function setMyTeam(ids: number[]) {
  router.replace({ query: { ...route.query, my: ids.length ? ids.join(",") : undefined } });
}
function setOppTeam(ids: number[]) {
  router.replace({ query: { ...route.query, opp: ids.length ? ids.join(",") : undefined } });
}

function addToMyTeam(id: number) {
  if (myTeamIds.value.length < MAX_POOL && !myTeamIds.value.includes(id)) {
    setMyTeam([...myTeamIds.value, id]);
  }
}
function removeFromMyTeam(index: number) {
  const next = [...myTeamIds.value];
  next.splice(index, 1);
  setMyTeam(next);
}
function clearMyTeam() { setMyTeam([]); }

function addToOppTeam(id: number) {
  if (oppTeamIds.value.length < MAX_POOL && !oppTeamIds.value.includes(id)) {
    setOppTeam([...oppTeamIds.value, id]);
  }
}
function removeFromOppTeam(index: number) {
  const next = [...oppTeamIds.value];
  next.splice(index, 1);
  setOppTeam(next);
}
function clearOppTeam() { setOppTeam([]); }

function createTeamSaveQuery(side: "my" | "opp"): Record<string, string> {
  const my = myTeamIds.value.join(",");
  const opp = oppTeamIds.value.join(",");
  return {
    members: side === "my" ? my : opp,
    side,
    ...(my ? { my } : {}),
    ...(opp ? { opp } : {}),
  };
}

// ── Persistence ───────────────────────────────────────────────────────────────

const LS_MY  = "team-matchup.my";
const LS_OPP = "team-matchup.opp";

onMounted(() => {
  const updates: Record<string, string> = {};
  if (!route.query.my)  { const v = localStorage.getItem(LS_MY);  if (v) updates.my  = v; }
  if (!route.query.opp) { const v = localStorage.getItem(LS_OPP); if (v) updates.opp = v; }
  if (Object.keys(updates).length > 0) {
    router.replace({ query: { ...route.query, ...updates } });
  }
});

watch(myTeamIds,  ids => ids.length ? localStorage.setItem(LS_MY,  ids.join(",")) : localStorage.removeItem(LS_MY));
watch(oppTeamIds, ids => ids.length ? localStorage.setItem(LS_OPP, ids.join(",")) : localStorage.removeItem(LS_OPP));

// ── Stored local teams ───────────────────────────────────────────────────────

const storedTeams = ref<StoredTeam[]>(loadStoredTeams());
const storedTeamsOpen = ref(true);
const storedPokemonIds = computed(() => [
  ...new Set(storedTeams.value.flatMap(team => team.members.map(member => member.pokemonId)))
]);

const storedPokemonResults = useQueries({
  queries: computed(() => storedPokemonIds.value.map(id => ({
    queryKey: ["pokemon", locale.value, id] as const,
    queryFn: () => fetchPokemon(id),
  }))),
});

const storedPokemonById = computed(() => {
  const entries: [number, Pokemon][] = [];
  storedPokemonIds.value.forEach((id, index) => {
    const pokemon = storedPokemonResults.value[index]?.data?.data ?? null;
    if (pokemon) entries.push([id, pokemon]);
  });
  return new Map(entries);
});

function loadStoredTeamAsMy(team: StoredTeam) {
  setMyTeam(team.members.map(member => member.pokemonId));
}

function loadStoredTeamAsOpponent(team: StoredTeam) {
  setOppTeam(team.members.map(member => member.pokemonId));
}

function getStoredPokemon(pokemonId: number): Pokemon | null {
  return storedPokemonById.value.get(pokemonId) ?? null;
}

function storedTeamMemberNames(team: StoredTeam): string {
  return team.members
    .map(member => getStoredPokemon(member.pokemonId)?.name ?? `#${formatId(member.pokemonId)}`)
    .join(", ");
}

// ── Search state ─────────────────────────────────────────────────────────────

const searchMy = ref("");
const searchOpp = ref("");
const debouncedMy = useDebouncedValue(searchMy, 250);
const debouncedOpp = useDebouncedValue(searchOpp, 250);
const showDropMy = ref(false);
const showDropOpp = ref(false);

function selectMy(p: PokemonListItem) {
  addToMyTeam(p.id);
  searchMy.value = "";
  showDropMy.value = false;
}
function selectOpp(p: PokemonListItem) {
  addToOppTeam(p.id);
  searchOpp.value = "";
  showDropOpp.value = false;
}
function onBlurMy() { setTimeout(() => { showDropMy.value = false; }, 150); }
function onBlurOpp() { setTimeout(() => { showDropOpp.value = false; }, 150); }

const searchQueryMy = useQuery({
  queryKey: computed(() => ["pokemon-search", locale.value, debouncedMy.value]),
  queryFn: () => fetchPokemonList({ q: debouncedMy.value, limit: 8 }),
  enabled: computed(() => debouncedMy.value.trim().length > 0),
});
const searchQueryOpp = useQuery({
  queryKey: computed(() => ["pokemon-search", locale.value, debouncedOpp.value]),
  queryFn: () => fetchPokemonList({ q: debouncedOpp.value, limit: 8 }),
  enabled: computed(() => debouncedOpp.value.trim().length > 0),
});

const searchResultsMy = computed(() => searchQueryMy.data.value?.data ?? []);
const searchResultsOpp = computed(() => searchQueryOpp.data.value?.data ?? []);

// ── Dynamic pool queries ──────────────────────────────────────────────────────

const myPoolResults = useQueries({
  queries: computed(() => myTeamIds.value.map(id => ({
    queryKey: ["pokemon", locale.value, id] as const,
    queryFn: () => fetchPokemon(id),
  }))),
});

const oppPoolResults = useQueries({
  queries: computed(() => oppTeamIds.value.map(id => ({
    queryKey: ["pokemon", locale.value, id] as const,
    queryFn: () => fetchPokemon(id),
  }))),
});

const mySlotData = computed(() =>
  myTeamIds.value.map((_, i) => ({
    pokemon: myPoolResults.value[i]?.data?.data ?? null,
    isPending: myPoolResults.value[i]?.isPending ?? true,
  }))
);
const oppSlotData = computed(() =>
  oppTeamIds.value.map((_, i) => ({
    pokemon: oppPoolResults.value[i]?.data?.data ?? null,
    isPending: oppPoolResults.value[i]?.isPending ?? true,
  }))
);

const myTeam = computed<Pokemon[]>(() =>
  mySlotData.value.map(s => s.pokemon).filter((p): p is Pokemon => p !== null)
);
const oppTeam = computed<Pokemon[]>(() =>
  oppSlotData.value.map(s => s.pokemon).filter((p): p is Pokemon => p !== null)
);

// ── Matchup matrices ─────────────────────────────────────────────────────────

const myStabTypes = computed(() => [...new Set(myTeam.value.flatMap(p => p.types))]);
const oppStabTypes = computed(() => [...new Set(oppTeam.value.flatMap(p => p.types))]);

interface MatrixRow {
  attackType: string;
  cells: Array<{ pokemon: Pokemon; multiplier: number }>;
  hitCount: number;
  isStab: boolean;
}

function buildMatrix(stabTypes: string[], defenderTeam: Pokemon[]): MatrixRow[] {
  const stabSet = new Set(stabTypes);
  return ALL_TYPES
    .map(type => {
      const cells = defenderTeam.map(pkmn => ({
        pokemon: pkmn,
        multiplier: getAttackMultiplierForTypes(type, pkmn.types),
      }));
      const hitCount = cells.filter(c => c.multiplier >= 2).length;
      return { attackType: type, cells, hitCount, isStab: stabSet.has(type) };
    })
    .sort((a, b) => b.hitCount - a.hitCount || (Number(b.isStab) - Number(a.isStab)) || a.attackType.localeCompare(b.attackType));
}

const myOffenseMatrix  = computed<MatrixRow[]>(() => buildMatrix(myStabTypes.value,  oppTeam.value));
const oppOffenseMatrix = computed<MatrixRow[]>(() => buildMatrix(oppStabTypes.value, myTeam.value));

const myGridStyle = computed(() => ({
  gridTemplateColumns: `var(--team-matrix-label, 88px) repeat(${oppTeam.value.length}, var(--team-matrix-cell, 40px)) var(--team-matrix-summary, 52px)`,
}));
const oppGridStyle = computed(() => ({
  gridTemplateColumns: `var(--team-matrix-label, 88px) repeat(${myTeam.value.length}, var(--team-matrix-cell, 40px)) var(--team-matrix-summary, 52px)`,
}));

// ── Solo-team defensive exposure (shown before opponent is added) ─────────────

const myDefenseExposure = computed(() =>
  ALL_TYPES
    .map(type => ({
      type,
      weakCount: myTeam.value.filter(p => getAttackMultiplierForTypes(type, p.types) >= 2).length,
      total: myTeam.value.length,
    }))
    .filter(e => e.weakCount > 0)
    .sort((a, b) => b.weakCount - a.weakCount || a.type.localeCompare(b.type))
);

// ── Stat comparison ──────────────────────────────────────────────────────────

function avgStats(team: Pokemon[]): Record<string, number> {
  if (!team.length) return {};
  const result: Record<string, number> = {};
  for (const stat of STAT_ORDER) {
    result[stat] = Math.round(team.reduce((sum, p) => sum + (p.stats[stat] ?? 0), 0) / team.length);
  }
  return result;
}

const myAvgStats = computed(() => avgStats(myTeam.value));
const oppAvgStats = computed(() => avgStats(oppTeam.value));

const statRows = computed(() =>
  STAT_ORDER.map(stat => {
    const a = myAvgStats.value[stat] ?? 0;
    const b = oppAvgStats.value[stat] ?? 0;
    return { stat, a, b, aWins: a > b, bWins: b > a };
  })
);

const speedTierList = computed(() => {
  const my  = myTeam.value.map(p => ({ pokemon: p, team: "my"  as const }));
  const opp = oppTeam.value.map(p => ({ pokemon: p, team: "opp" as const }));
  return [...my, ...opp].sort((a, b) => (b.pokemon.stats["speed"] ?? 0) - (a.pokemon.stats["speed"] ?? 0));
});

// ── Helpers ──────────────────────────────────────────────────────────────────

function formatId(id: number): string {
  return String(id).padStart(3, "0");
}

function statBarPct(value: number): number {
  return Math.min(100, Math.round((value / MAX_STAT) * 100));
}

function weakPct(weak: number, total: number): number {
  return total > 0 ? Math.round((weak / total) * 100) : 0;
}

function pokemonSprite(pkmn: Pokemon): string {
  return pkmn.sprites?.official_artwork ?? pkmn.sprites?.front_default ?? '';
}

function cellClass(mult: number): string {
  if (mult === 0)    return 'border-gray-200 bg-gray-100 text-gray-400';
  if (mult >= 4)     return 'border-green-300 bg-green-100 text-green-800';
  if (mult >= 2)     return 'border-green-200 bg-green-50 text-green-700';
  if (mult <= 0.25)  return 'border-red-200 bg-red-100 text-red-700';
  if (mult < 1)      return 'border-red-100 bg-red-50 text-red-400';
  return 'border-transparent bg-transparent text-slate-300';
}

function formatMult(mult: number): string {
  if (mult === 0)   return '0';
  if (mult >= 4)    return '4×';
  if (mult >= 2)    return '2×';
  if (mult <= 0.25) return '¼';
  if (mult < 1)     return '½';
  return '·';
}

const statsOpen = ref(false);
const speedOpen = ref(false);
</script>

<style scoped>
@media (max-width: 640px) {
  .team-matrix-scroll {
    --team-matrix-label: 72px;
    --team-matrix-cell: 32px;
    --team-matrix-summary: 36px;
    margin-inline: -0.25rem;
    padding-inline: 0.25rem;
  }

  .team-matrix-sticky-col {
    position: sticky;
    left: 0;
    z-index: 1;
    min-width: 0;
    background: rgba(248, 253, 255, 0.96);
    box-shadow: 8px 0 12px -12px rgba(18, 48, 61, 0.35);
  }
}
</style>

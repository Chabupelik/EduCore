<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    columns: number;
    rows?: number;
    badgeColumn?: number;
    subtitleColumn?: number;
    hasActions?: boolean;
  }>(),
  {
    rows: 6,
    badgeColumn: -1,
    subtitleColumn: -1,
    hasActions: false,
  },
);

const WIDTH_CLASSES = ['w-24', 'w-44', 'w-20', 'w-36', 'w-28', 'w-16'] as const;

function barWidthClass(row: number, colIndex: number): string {
  if (colIndex === 0 && props.columns >= 5) return 'w-20';
  return WIDTH_CLASSES[(row + colIndex) % WIDTH_CLASSES.length];
}
</script>

<template>
  <tbody
    class="skeleton divide-y divide-app-border"
    aria-busy="true"
    aria-hidden="true"
    inert
  >
    <tr v-for="row in rows" :key="row">
      <td v-for="col in columns" :key="col" class="px-4 py-3.5">
        <div
          v-if="hasActions && col === columns"
          class="flex items-center justify-end gap-1.5"
        >
          <span class="skeleton-btn w-7" />
          <span class="skeleton-btn w-7" />
        </div>
        <span
          v-else-if="col - 1 === badgeColumn"
          class="skeleton-pill w-24"
        />
        <div
          v-else-if="col - 1 === subtitleColumn"
          class="space-y-1.5"
        >
          <span class="skeleton-bar" :class="barWidthClass(row, col)" />
          <span class="skeleton-bar skeleton-bar--xs w-28" />
        </div>
        <span
          v-else
          class="skeleton-bar"
          :class="barWidthClass(row, col)"
        />
      </td>
    </tr>
  </tbody>
</template>

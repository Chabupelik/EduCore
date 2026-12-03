<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, useId, watch } from 'vue';
import { X } from 'lucide-vue-next';

const props = withDefaults(
  defineProps<{
    open: boolean;
    title: string;
    maxWidthClass?: string;
    lightDismiss?: boolean;
  }>(),
  {
    maxWidthClass: 'max-w-lg',
    lightDismiss: true,
  },
);

const emit = defineEmits<{
  close: [];
}>();

const titleId = useId();
const dialogRef = ref<HTMLDialogElement | null>(null);
let pressedOutside = false;

function syncModalState(shouldOpen: boolean): void {
  const el = dialogRef.value;
  if (!el) return;
  if (shouldOpen && !el.open) {
    el.showModal();
  } else if (!shouldOpen && el.open) {
    el.close();
  }
}

watch(
  () => props.open,
  (val) => syncModalState(val),
  { flush: 'post' },
);

function isOutsideDialog(e: PointerEvent, dialog: HTMLDialogElement): boolean {
  const r = dialog.getBoundingClientRect();
  return (
    e.clientX < r.left ||
    e.clientX > r.right ||
    e.clientY < r.top ||
    e.clientY > r.bottom
  );
}

function handlePointerDown(e: PointerEvent): void {
  const el = dialogRef.value;
  if (!el || !props.lightDismiss || 'closedBy' in HTMLDialogElement.prototype) return;
  pressedOutside = isOutsideDialog(e, el);
}

function handlePointerUp(e: PointerEvent): void {
  const el = dialogRef.value;
  if (!el || !props.lightDismiss || 'closedBy' in HTMLDialogElement.prototype) return;
  if (pressedOutside && isOutsideDialog(e, el)) {
    el.close();
  }
  pressedOutside = false;
}

function handleNativeClose(): void {
  if (dialogRef.value) {
    dialogRef.value.returnValue = '';
  }
  if (props.open) {
    emit('close');
  }
}

onMounted(() => {
  syncModalState(props.open);
});

onBeforeUnmount(() => {
  if (dialogRef.value?.open) {
    dialogRef.value.close();
  }
});
</script>

<template>
  <dialog
    ref="dialogRef"
    :aria-labelledby="titleId"
    :closedby="lightDismiss ? 'any' : 'closerequest'"
    class="w-[calc(100%-2rem)] rounded-2xl border border-app-border bg-app-card p-0 text-app-text shadow-xl m-auto"
    :class="maxWidthClass"
    @close="handleNativeClose"
    @pointerdown="handlePointerDown"
    @pointerup="handlePointerUp"
  >
    <div class="flex items-center justify-between border-b border-app-border px-5 py-4">
      <h1 :id="titleId" class="text-lg font-semibold text-app-text">
        {{ title }}
      </h1>
      <button
        type="button"
        aria-label="Закрыть окно"
        class="inline-flex h-9 w-9 items-center justify-center rounded-lg text-app-muted hover:bg-app-cardSubtle hover:text-app-text transition-colors"
        @click="dialogRef?.close()"
      >
        <X class="h-5 w-5" />
      </button>
    </div>
    <div class="p-5">
      <slot />
    </div>
  </dialog>
</template>

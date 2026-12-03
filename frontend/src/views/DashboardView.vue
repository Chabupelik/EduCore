<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { RouterLink } from 'vue-router';
import {
  AlertTriangle,
  Award,
  BarChart3,
  BookOpen,
  Building2,
  GraduationCap,
  Layers,
  TrendingUp,
  Users,
} from 'lucide-vue-next';
import { reportsApi } from '../api/reports';
import type { DashboardSummary } from '../types/report';
import AppLayout from '../components/layout/AppLayout.vue';

const summary = ref<DashboardSummary | null>(null);
const loading = ref(true);

onMounted(async () => {
  try {
    summary.value = await reportsApi.getDashboard();
  } finally {
    loading.value = false;
  }
});
</script>

<template>
  <AppLayout>
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 class="text-2xl font-bold tracking-tight">Обзор учебной части</h1>
          <p class="text-sm text-app-muted mt-1">
            Сводные показатели контингента, учебного плана и успеваемости
          </p>
        </div>
        <div class="flex flex-wrap gap-2">
          <RouterLink
            to="/grades"
            class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2.5 text-sm font-semibold text-white hover:bg-app-accentLight"
          >
            <Award class="h-4 w-4" />
            <span>Выставить оценки</span>
          </RouterLink>
          <RouterLink
            to="/reports"
            class="inline-flex items-center gap-2 rounded-xl border border-app-border bg-app-card px-4 py-2.5 text-sm font-medium hover:bg-app-cardSubtle"
          >
            <BarChart3 class="h-4 w-4" />
            <span>Выходные отчёты</span>
          </RouterLink>
        </div>
      </div>

      <div v-if="loading" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div
          v-for="i in 8"
          :key="i"
          class="h-28 rounded-2xl border border-app-border bg-app-card animate-pulse"
        />
      </div>

      <div v-else-if="summary" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="rounded-2xl border border-app-border bg-app-card p-5">
          <div class="flex items-center justify-between">
            <span class="text-sm text-app-muted">Активные студенты</span>
            <GraduationCap class="h-5 w-5 text-app-accent" />
          </div>
          <p class="mt-3 text-3xl font-bold">{{ summary.active_students_count }}</p>
        </div>

        <div class="rounded-2xl border border-app-border bg-app-card p-5">
          <div class="flex items-center justify-between">
            <span class="text-sm text-app-muted">Учебные группы</span>
            <Users class="h-5 w-5 text-blue-500" />
          </div>
          <p class="mt-3 text-3xl font-bold">{{ summary.groups_count }}</p>
        </div>

        <div class="rounded-2xl border border-app-border bg-app-card p-5">
          <div class="flex items-center justify-between">
            <span class="text-sm text-app-muted">Средний балл</span>
            <TrendingUp class="h-5 w-5 text-emerald-500" />
          </div>
          <p class="mt-3 text-3xl font-bold">
            {{ summary.average_gpa !== null ? summary.average_gpa.toFixed(2) : '—' }}
          </p>
        </div>

        <div class="rounded-2xl border border-app-border bg-app-card p-5">
          <div class="flex items-center justify-between">
            <span class="text-sm text-app-muted">Задолженности</span>
            <AlertTriangle class="h-5 w-5 text-rose-500" />
          </div>
          <p class="mt-3 text-3xl font-bold text-rose-600 dark:text-rose-400">
            {{ summary.debts_count }}
          </p>
        </div>

        <div class="rounded-2xl border border-app-border bg-app-card p-5">
          <div class="flex items-center justify-between">
            <span class="text-sm text-app-muted">Отделения</span>
            <Building2 class="h-5 w-5 text-app-muted" />
          </div>
          <p class="mt-3 text-2xl font-bold">{{ summary.departments_count }}</p>
        </div>

        <div class="rounded-2xl border border-app-border bg-app-card p-5">
          <div class="flex items-center justify-between">
            <span class="text-sm text-app-muted">Специальности</span>
            <Layers class="h-5 w-5 text-app-muted" />
          </div>
          <p class="mt-3 text-2xl font-bold">{{ summary.specialties_count }}</p>
        </div>

        <div class="rounded-2xl border border-app-border bg-app-card p-5">
          <div class="flex items-center justify-between">
            <span class="text-sm text-app-muted">Преподаватели</span>
            <Users class="h-5 w-5 text-app-muted" />
          </div>
          <p class="mt-3 text-2xl font-bold">{{ summary.teachers_count }}</p>
        </div>

        <div class="rounded-2xl border border-app-border bg-app-card p-5">
          <div class="flex items-center justify-between">
            <span class="text-sm text-app-muted">Дисциплины</span>
            <BookOpen class="h-5 w-5 text-app-muted" />
          </div>
          <p class="mt-3 text-2xl font-bold">{{ summary.disciplines_count }}</p>
        </div>
      </div>
    </div>
  </AppLayout>
</template>

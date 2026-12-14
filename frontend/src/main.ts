import { createApp } from 'vue';
import { createPinia } from 'pinia';
import App from './App.vue';
import { setRequestActivityHandlers } from './api/client';
import router from './router';
import { useUiStore } from './stores/ui';
import './style.css';

const app = createApp(App);
const pinia = createPinia();
app.use(pinia);

const ui = useUiStore(pinia);
setRequestActivityHandlers(
  () => ui.beginRequest(),
  () => ui.endRequest(),
);

app.use(router);
app.mount('#app');

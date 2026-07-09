import { createRouter, createWebHistory } from 'vue-router'

const Home = () => import('./pages/Home.vue')
const Learn = () => import('./pages/Learn.vue')

const routes = [
  { path: '/', name: 'home', component: Home },
  { path: '/learn/:roomId', name: 'learn', component: Learn },
]

export default createRouter({ history: createWebHistory(), routes })

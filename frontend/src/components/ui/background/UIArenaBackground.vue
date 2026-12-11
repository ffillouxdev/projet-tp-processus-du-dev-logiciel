<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'

const containerRef = ref<HTMLElement | null>(null)
const isHovering = ref(false)

let targetX = 0
let targetY = 0
let currentX = 0
let currentY = 0
let rafId: number | null = null

function updateSpotlight(): void {
  currentX += (targetX - currentX) * 0.12
  currentY += (targetY - currentY) * 0.12

  if (containerRef.value) {
    containerRef.value.style.setProperty('--mouse-x', `${currentX.toFixed(1)}px`)
    containerRef.value.style.setProperty('--mouse-y', `${currentY.toFixed(1)}px`)
  }

  const dx = Math.abs(targetX - currentX)
  const dy = Math.abs(targetY - currentY)
  if (dx > 0.2 || dy > 0.2) {
    rafId = requestAnimationFrame(updateSpotlight)
  } else {
    rafId = null
  }
}

function handleMouseMove(event: MouseEvent): void {
  targetX = event.clientX
  targetY = event.clientY
  if (!isHovering.value) {
    currentX = targetX
    currentY = targetY
    isHovering.value = true
  }
  if (rafId === null) {
    rafId = requestAnimationFrame(updateSpotlight)
  }
}

function handleMouseLeave(): void {
  isHovering.value = false
}

onMounted(() => {
  window.addEventListener('mousemove', handleMouseMove, { passive: true })
  document.addEventListener('mouseleave', handleMouseLeave)
})

onUnmounted(() => {
  window.removeEventListener('mousemove', handleMouseMove)
  document.removeEventListener('mouseleave', handleMouseLeave)
  if (rafId !== null) {
    cancelAnimationFrame(rafId)
  }
})
</script>

<template>
  <div
    ref="containerRef"
    class="arena-bg-layer pointer-events-none fixed inset-0 z-0 overflow-hidden"
    :class="{ 'is-active': isHovering }"
    aria-hidden="true"
  >
    <!-- Ambient drifting orbs -->
    <div class="arena-orb arena-orb-1" />
    <div class="arena-orb arena-orb-2" />
    <div class="arena-orb arena-orb-3" />

    <!-- Cursor-following spotlight glow -->
    <div class="arena-spotlight" />

    <!-- Cursor-illuminated tactical grid -->
    <div class="arena-grid-highlight" />
  </div>
</template>

<style scoped>
.arena-bg-layer {
  --mouse-x: 50vw;
  --mouse-y: 30vh;
}

.arena-orb {
  position: absolute;
  border-radius: 9999px;
  filter: blur(80px);
  opacity: 0.35;
  will-change: transform;
  animation: arena-float 16s ease-in-out infinite alternate;
}

.arena-orb-1 {
  top: -10%;
  left: 5%;
  width: 34rem;
  height: 34rem;
  background: radial-gradient(circle, rgba(79, 70, 229, 0.35), transparent 70%);
}

.arena-orb-2 {
  top: 10%;
  right: 0%;
  width: 30rem;
  height: 30rem;
  background: radial-gradient(circle, rgba(139, 92, 246, 0.32), transparent 70%);
  animation-delay: -5s;
  animation-duration: 20s;
}

.arena-orb-3 {
  bottom: -15%;
  left: 35%;
  width: 32rem;
  height: 32rem;
  background: radial-gradient(circle, rgba(14, 165, 233, 0.25), transparent 70%);
  animation-delay: -9s;
  animation-duration: 24s;
}

:global(.dark) .arena-orb {
  opacity: 0.55;
}

.arena-spotlight {
  position: absolute;
  inset: 0;
  opacity: 0;
  transition: opacity 0.35s ease;
  background: radial-gradient(
    420px circle at var(--mouse-x) var(--mouse-y),
    rgba(79, 70, 229, 0.14),
    rgba(139, 92, 246, 0.06) 45%,
    transparent 75%
  );
}

:global(.dark) .arena-spotlight {
  background: radial-gradient(
    500px circle at var(--mouse-x) var(--mouse-y),
    rgba(59, 130, 246, 0.28),
    rgba(139, 92, 246, 0.14) 45%,
    transparent 75%
  );
}

.arena-grid-highlight {
  position: absolute;
  inset: 0;
  opacity: 0;
  transition: opacity 0.35s ease;
  background-image:
    linear-gradient(to right, rgba(79, 70, 229, 0.22) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(79, 70, 229, 0.22) 1px, transparent 1px);
  background-size: 40px 40px;
  mask-image: radial-gradient(
    260px circle at var(--mouse-x) var(--mouse-y),
    black 0%,
    transparent 80%
  );
  -webkit-mask-image: radial-gradient(
    260px circle at var(--mouse-x) var(--mouse-y),
    black 0%,
    transparent 80%
  );
}

:global(.dark) .arena-grid-highlight {
  background-image:
    linear-gradient(to right, rgba(96, 165, 250, 0.45) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(167, 139, 250, 0.45) 1px, transparent 1px);
  background-size: 40px 40px;
}

.arena-bg-layer.is-active .arena-spotlight,
.arena-bg-layer.is-active .arena-grid-highlight {
  opacity: 1;
}

@keyframes arena-float {
  0% {
    transform: translate3d(0, 0, 0) scale(1);
  }
  100% {
    transform: translate3d(28px, 20px, 0) scale(1.08);
  }
}

@media (prefers-reduced-motion: reduce) {
  .arena-orb {
    animation: none;
  }
  .arena-spotlight,
  .arena-grid-highlight {
    display: none;
  }
}
</style>

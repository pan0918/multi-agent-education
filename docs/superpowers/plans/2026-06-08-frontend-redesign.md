# Frontend Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the frontend into a polished learning workspace with a stronger app shell, richer chat surface, contextual learning side rail, and redesigned progress/settings pages.

**Architecture:** Keep the current React + Tailwind + WebSocket data flow intact while reorganizing presentation into a workspace-first layout. Introduce a shared visual system in `globals.css`, reuse existing hooks and APIs, and only make small type-level fixes needed to keep the build green.

**Tech Stack:** React 18, TypeScript, Vite, Tailwind CSS 4, lucide-react

---

### Task 1: Theme Foundation And App Shell

**Files:**
- Modify: `frontend/src/globals.css`
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/components/Sidebar.tsx`
- Verify: `frontend/package.json`

- [ ] Refresh theme tokens and global background treatment in `frontend/src/globals.css`.
- [ ] Rebuild `frontend/src/App.tsx` into a workspace shell with stronger spacing and responsive layout.
- [ ] Redesign `frontend/src/components/Sidebar.tsx` to feel like a product navigation rail.
- [ ] Run: `npm run build`
- [ ] Expected: build proceeds past shell/sidebar changes without new TypeScript errors beyond any known remaining UI issues.

### Task 2: Workspace Chat Surface

**Files:**
- Modify: `frontend/src/components/ChatView.tsx`
- Modify: `frontend/src/components/ChatMessage.tsx`
- Modify: `frontend/src/components/AgentBadge.tsx`
- Modify: `frontend/src/components/ChatComposer.tsx`
- Modify: `frontend/src/components/KnowledgeSelector.tsx`

- [ ] Redesign the chat workspace so the center column contains a hero summary, message stream, and premium composer.
- [ ] Update message and badge styling so agent identity, metadata, and user messages feel cohesive.
- [ ] Upgrade the composer and knowledge selector to match the new design system.
- [ ] Run: `npm run build`
- [ ] Expected: build succeeds or only remaining errors are outside the files touched in this task.

### Task 3: Learning Context Rail And Shared View Types

**Files:**
- Modify: `frontend/src/lib/types.ts`
- Modify: `frontend/src/hooks/useChat.ts`
- Modify: `frontend/src/components/ChatView.tsx`

- [ ] Add any small derived UI types needed for the workspace summary and right-rail cards.
- [ ] Surface enough chat/progress context to populate the workspace side rail without changing backend APIs.
- [ ] Add current-topic, next-step, weak-point, and strong-point presentation blocks inside the workspace layout.
- [ ] Run: `npm run build`
- [ ] Expected: the workspace compiles cleanly with the new contextual side rail.

### Task 4: Progress Redesign And Build Fix

**Files:**
- Modify: `frontend/src/components/ProgressView.tsx`

- [ ] Redesign the progress page into a more editorial, insight-first screen.
- [ ] Fix the existing `StatCard` type mismatch by normalizing stat values to strings.
- [ ] Make weak/strong point sections and summary metrics consistent with the workspace design language.
- [ ] Run: `npm run build`
- [ ] Expected: the previous `ProgressView.tsx` type error is gone.

### Task 5: Settings Redesign

**Files:**
- Modify: `frontend/src/components/SettingsView.tsx`

- [ ] Restyle the settings page to align with the workspace system while preserving current save/test behavior.
- [ ] Improve spacing, provider cards, field grouping, and status feedback.
- [ ] Run: `npm run build`
- [ ] Expected: settings changes compile cleanly and preserve existing interactions.

### Task 6: Responsive Polish And Final Verification

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/components/Sidebar.tsx`
- Modify: `frontend/src/components/ChatView.tsx`
- Modify: `frontend/src/components/ProgressView.tsx`
- Modify: `frontend/src/components/SettingsView.tsx`
- Modify: `frontend/src/globals.css`

- [ ] Do a responsive pass so the three-column workspace collapses cleanly on smaller screens.
- [ ] Remove any visual rough edges introduced by the redesign.
- [ ] Run: `npm run build`
- [ ] Expected: exit code `0` with a successful production build.


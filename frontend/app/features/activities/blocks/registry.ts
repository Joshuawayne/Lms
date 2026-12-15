/**
 * Block registry: label, icon, default data, and the editor and view for each reserved family.
 * Adding a new interaction means adding a validator (Python), an editor and a view here.
 */
import type { Component } from 'vue'
import type { BlockDataMap, BlockType } from '~/features/activities/blocks/types'
import InstructionEditor from '~/features/activities/blocks/instruction/InstructionEditor.vue'
import InstructionView from '~/features/activities/blocks/instruction/InstructionView.vue'
import ResourceEditor from '~/features/activities/blocks/resource/ResourceEditor.vue'
import ResourceView from '~/features/activities/blocks/resource/ResourceView.vue'
import QuestionEditor from '~/features/activities/blocks/question/QuestionEditor.vue'
import QuestionView from '~/features/activities/blocks/question/QuestionView.vue'
import VideoEditor from '~/features/activities/blocks/video/VideoEditor.vue'
import VideoView from '~/features/activities/blocks/video/VideoView.vue'
import DecisionEditor from '~/features/activities/blocks/decision/DecisionEditor.vue'
import DecisionView from '~/features/activities/blocks/decision/DecisionView.vue'
import CodeEditor from '~/features/activities/blocks/code/CodeEditor.vue'
import CodeView from '~/features/activities/blocks/code/CodeView.vue'
import ProjectEditor from '~/features/activities/blocks/project/ProjectEditor.vue'
import ProjectView from '~/features/activities/blocks/project/ProjectView.vue'
import ReflectionEditor from '~/features/activities/blocks/reflection/ReflectionEditor.vue'
import ReflectionView from '~/features/activities/blocks/reflection/ReflectionView.vue'

export interface BlockDefinition<T extends BlockType = BlockType> {
  type: T
  label: string
  icon: string
  hint: string
  defaults: () => BlockDataMap[T]
  editor: Component
  view: Component
}

export const BLOCKS: { [K in BlockType]: BlockDefinition<K> } = {
  instruction: {
    type: 'instruction', label: 'Instruction', icon: 'i-lucide-text', hint: 'Explain the task or a concept.',
    defaults: () => ({ text: '' }), editor: InstructionEditor, view: InstructionView,
  },
  resource: {
    type: 'resource', label: 'Resource', icon: 'i-lucide-link', hint: 'A link to a document, image or website.',
    defaults: () => ({ title: '', url: 'https://' }), editor: ResourceEditor, view: ResourceView,
  },
  question: {
    type: 'question', label: 'Question', icon: 'i-lucide-circle-help', hint: 'Multiple choice or short answer.',
    defaults: () => ({ prompt: '', kind: 'single_choice', options: [{ id: 'a', text: '' }, { id: 'b', text: '' }] }),
    editor: QuestionEditor, view: QuestionView,
  },
  video: {
    type: 'video', label: 'Video', icon: 'i-lucide-video', hint: 'A video with timed questions or reflection prompts.',
    defaults: () => ({ url: 'https://', prompts: [] }), editor: VideoEditor, view: VideoView,
  },
  decision: {
    type: 'decision', label: 'Decision', icon: 'i-lucide-git-branch', hint: 'Let learners choose a path.',
    defaults: () => ({ prompt: '', choices: [{ id: 'a', label: '', goto: 'end' }, { id: 'b', label: '', goto: 'end' }] }),
    editor: DecisionEditor, view: DecisionView,
  },
  code: {
    type: 'code', label: 'Code', icon: 'i-lucide-code-xml', hint: 'Starter code and hints (nothing is run).',
    defaults: () => ({ language: 'scratch', starter: '', hints: [] }), editor: CodeEditor, view: CodeView,
  },
  project: {
    type: 'project', label: 'Project', icon: 'i-lucide-wrench', hint: 'A practical brief with milestones.',
    defaults: () => ({ brief: '', milestones: [], group_work: false }), editor: ProjectEditor, view: ProjectView,
  },
  reflection: {
    type: 'reflection', label: 'Reflection', icon: 'i-lucide-message-circle-question', hint: 'Plan, review and choose a next step.',
    defaults: () => ({ prompts: ['What worked?', 'What would you change next time?'] }), editor: ReflectionEditor, view: ReflectionView,
  },
}

export const BLOCK_ORDER: BlockType[] = ['instruction', 'resource', 'question', 'video', 'decision', 'code', 'project', 'reflection']

export const CATEGORY_LABELS: Record<string, string> = {
  lesson: 'Lesson',
  worksheet: 'Worksheet',
  quiz: 'Quiz',
  interactive_video: 'Interactive video',
  branching: 'Branching',
  coding: 'Coding',
  project: 'Project',
  reflection: 'Reflection',
}

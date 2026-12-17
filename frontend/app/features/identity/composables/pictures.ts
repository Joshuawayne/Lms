/**
 * The picture set for picture PINs (ages 6–8). Order and ids match the backend's PICTURES
 * (people/domain/learner_logins.py).
 */
export const PICTURE_ICONS: Record<string, { icon: string, label: string, colour: string }> = {
  sun: { icon: 'i-lucide-sun', label: 'Sun', colour: 'text-amber-500 bg-amber-50' },
  moon: { icon: 'i-lucide-moon', label: 'Moon', colour: 'text-indigo-500 bg-indigo-50' },
  star: { icon: 'i-lucide-star', label: 'Star', colour: 'text-yellow-500 bg-yellow-50' },
  tree: { icon: 'i-lucide-tree-pine', label: 'Tree', colour: 'text-emerald-600 bg-emerald-50' },
  cat: { icon: 'i-lucide-cat', label: 'Cat', colour: 'text-orange-500 bg-orange-50' },
  dog: { icon: 'i-lucide-dog', label: 'Dog', colour: 'text-amber-700 bg-amber-50' },
  fish: { icon: 'i-lucide-fish', label: 'Fish', colour: 'text-sky-500 bg-sky-50' },
  bird: { icon: 'i-lucide-bird', label: 'Bird', colour: 'text-cyan-600 bg-cyan-50' },
  car: { icon: 'i-lucide-car', label: 'Car', colour: 'text-rose-500 bg-rose-50' },
  boat: { icon: 'i-lucide-sailboat', label: 'Boat', colour: 'text-blue-600 bg-blue-50' },
  apple: { icon: 'i-lucide-apple', label: 'Apple', colour: 'text-red-500 bg-red-50' },
  house: { icon: 'i-lucide-house', label: 'House', colour: 'text-purple-500 bg-purple-50' },
}

export const PICTURE_IDS = Object.keys(PICTURE_ICONS)

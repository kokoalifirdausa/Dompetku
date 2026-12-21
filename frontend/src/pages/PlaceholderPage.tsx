import { Construction } from 'lucide-react'

export function PlaceholderPage({ title, description }: { title: string; description: string }) {
  return (
    <div className="mx-auto max-w-2xl py-16">
      <div className="flex flex-col items-center rounded-2xl border border-border bg-surface p-10 text-center">
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-accent/15 text-accent">
          <Construction className="h-6 w-6" />
        </div>
        <h1 className="text-xl font-bold">{title}</h1>
        <p className="mt-2 max-w-md text-sm text-muted">{description}</p>
      </div>
    </div>
  )
}

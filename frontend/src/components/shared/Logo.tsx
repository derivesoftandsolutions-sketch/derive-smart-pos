// Placeholder mark until the real logo SVG is supplied: replace the contents of this one file.
export function Logo({ className = "h-9 w-9" }: { className?: string }) {
  return (
    <div className={`${className} flex items-center justify-center rounded-xl bg-gradient-to-br from-purple-600 to-blue-500 font-bold text-white shadow-lg`}>
      D
    </div>
  );
}

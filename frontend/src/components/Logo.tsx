import Link from "next/link";

export function Logo({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="flex items-center gap-2 font-semibold tracking-tight">
      <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
        <rect width="26" height="26" rx="7" className="fill-brand-600" />
        <rect x="6" y="13" width="3.2" height="7" rx="1" fill="white" />
        <rect x="11.4" y="9" width="3.2" height="11" rx="1" fill="white" />
        <rect x="16.8" y="5.5" width="3.2" height="14.5" rx="1" fill="white" opacity="0.85" />
      </svg>
      <span>DataStory</span>
    </Link>
  );
}

type Props = {
  className?: string;
  size?: number;
};

/** Контур звезды для избранного (как в топбаре). Заливку задаёт CSS у родителя (например `.vacancy-star--on`). */
export function FavoriteStarIcon({ className, size = 18 }: Props) {
  return (
    <svg className={className} viewBox="0 0 24 24" width={size} height={size} aria-hidden>
      <polygon
        fill="none"
        stroke="currentColor"
        strokeWidth="1.35"
        strokeLinejoin="round"
        strokeLinecap="round"
        points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"
      />
    </svg>
  );
}

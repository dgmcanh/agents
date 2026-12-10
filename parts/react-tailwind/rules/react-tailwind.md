# React, Tailwind and TypeScript rules: no class constants, date-fns for date math

- **Date math in JavaScript or TypeScript uses `date-fns`** (`addMonths`, `startOfMonth`, `eachDayOfInterval`, `format`, `parseISO`), never hand-written `Date` arithmetic, unless the repo already uses another date library such as `luxon`. Add `date-fns` where it is missing, but never to a browser entry whose import map does not serve it.

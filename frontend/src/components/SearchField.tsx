import { Search } from "lucide-react";

export function SearchField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <label className="search">
      <Search aria-hidden />
      <input
        type="search"
        aria-label="搜尋攝影機"
        placeholder="搜尋名稱、位置或 IP"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

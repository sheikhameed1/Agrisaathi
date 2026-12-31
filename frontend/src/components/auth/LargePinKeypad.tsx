import React from "react";
import { Delete } from "lucide-react";

interface Props {
  value: string;
  onChange: (pin: string) => void;
  maxLength?: number;
  disabled?: boolean;
  backspaceLabel?: string;
  clearLabel?: string;
}

/**
 * Clean large numeric keypad inspired by accessible mobile PIN design.
 * Security rule: PIN digits are masked and NEVER spoken aloud.
 */
export const LargePinKeypad: React.FC<Props> = ({
  value,
  onChange,
  maxLength = 6,
  disabled = false,
  backspaceLabel = "हटाएं",
  clearLabel = "Clear PIN",
}) => {
  const press = (digit: string) => {
    if (disabled || value.length >= maxLength) return;
    onChange(value + digit);
  };

  const backspace = () => {
    if (disabled || value.length === 0) return;
    onChange(value.slice(0, -1));
  };

  const clear = () => {
    if (disabled || value.length === 0) return;
    onChange("");
  };

  return (
    <div className="space-y-5">
      {/* Crisp hollow / filled dot indicators */}
      <div
        className="flex items-center justify-center gap-3.5 py-1"
        aria-label={`${value.length} of ${maxLength} digits entered`}
      >
        {Array.from({ length: maxLength }).map((_, i) => (
          <div
            key={i}
            className={`h-4 w-4 rounded-full border-2 transition-all ${
              i < value.length
                ? "scale-110 border-leaf-700 bg-leaf-600"
                : "border-soil-700/50 bg-transparent"
            }`}
          />
        ))}
      </div>

      {/* Tactile rounded white numeric keys */}
      <div className="grid grid-cols-3 gap-3">
        {["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((d) => (
          <button
            key={d}
            type="button"
            disabled={disabled}
            onClick={() => press(d)}
            className="touch-target h-14 rounded-2xl border border-soil-200 bg-white text-2xl font-bold text-soil-900 shadow-sm transition hover:border-leaf-600/30 active:scale-95 active:bg-leaf-50 disabled:opacity-50"
          >
            {d}
          </button>
        ))}

        <button
          type="button"
          disabled={disabled || value.length === 0}
          onClick={clear}
          aria-label={clearLabel}
          className="touch-target h-14 rounded-2xl border border-soil-200 bg-white text-sm font-semibold text-soil-800 shadow-sm transition hover:bg-cream-100 active:scale-95 disabled:opacity-50"
        >
          {clearLabel}
        </button>

        <button
          type="button"
          disabled={disabled}
          onClick={() => press("0")}
          className="touch-target h-14 rounded-2xl border border-soil-200 bg-white text-2xl font-bold text-soil-900 shadow-sm transition hover:border-leaf-600/30 active:scale-95 active:bg-leaf-50 disabled:opacity-50"
        >
          0
        </button>

        <button
          type="button"
          disabled={disabled}
          onClick={backspace}
          aria-label="Backspace"
          className="touch-target flex h-14 flex-col items-center justify-center gap-0.5 rounded-2xl border border-soil-200 bg-white text-soil-900 shadow-sm transition hover:bg-cream-100 active:scale-95 disabled:opacity-50"
        >
          <Delete className="h-5 w-5" />
          <span className="text-[11px] font-semibold leading-none">{backspaceLabel}</span>
        </button>
      </div>
    </div>
  );
};

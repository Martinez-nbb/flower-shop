import type { ChangeEvent } from "react";

import type { ColumnMeta, Option } from "../types";

interface FieldProps {
  column: ColumnMeta;
  value: unknown;
  onChange: (value: unknown) => void;
  options?: Option[];
  error?: string;
  disabled?: boolean;
}

export default function Field({ column, value, onChange, options, error, disabled }: FieldProps) {
  const inputId = `field-${column.name}`;
  const errorId = `${inputId}-error`;

  const handleText = (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    onChange(event.target.value);
  };

  const common = {
    id: inputId,
    name: column.name,
    disabled,
    "aria-invalid": error ? true : undefined,
    "aria-describedby": error ? errorId : undefined,
    className: error ? "input input-error" : "input",
  };

  let control;

  if (column.kind === "select") {
    control = (
      <select {...common} value={String(value ?? "")} onChange={handleText}>
        <option value="">Выберите значение</option>
        {column.choices.map((choice) => (
          <option key={choice} value={choice}>
            {choice}
          </option>
        ))}
      </select>
    );
  } else if (column.kind === "ref") {
    control = (
      <select {...common} value={String(value ?? "")} onChange={handleText}>
        <option value="">Выберите значение</option>
        {(options ?? []).map((option) => (
          <option key={option.id} value={option.id}>
            {option.label}
          </option>
        ))}
      </select>
    );
  } else if (column.kind === "bool") {
    control = (
      <label className="checkbox-row">
        <input
          id={inputId}
          type="checkbox"
          checked={Boolean(value)}
          disabled={disabled}
          onChange={(event) => onChange(event.target.checked)}
        />
        <span>Да</span>
      </label>
    );
  } else if (column.kind === "date") {
    control = <input {...common} type="date" value={String(value ?? "")} onChange={handleText} />;
  } else if (column.kind === "datetime") {
    control = <input {...common} type="datetime-local" value={String(value ?? "")} onChange={handleText} />;
  } else if (column.kind === "int" || column.kind === "decimal") {
    control = (
      <input
        {...common}
        type="number"
        inputMode="decimal"
        step={column.kind === "int" ? "1" : "0.01"}
        min={column.min_value ?? undefined}
        max={column.max_value ?? undefined}
        value={String(value ?? "")}
        onChange={handleText}
      />
    );
  } else if (column.max_length && column.max_length > 120) {
    control = (
      <textarea
        {...common}
        rows={3}
        maxLength={column.max_length}
        value={String(value ?? "")}
        onChange={handleText}
      />
    );
  } else {
    control = (
      <input
        {...common}
        type="text"
        maxLength={column.max_length ?? undefined}
        value={String(value ?? "")}
        onChange={handleText}
      />
    );
  }

  return (
    <div className="field">
      <label htmlFor={inputId} className="field-label">
        {column.label}
        {column.required && <span className="required-mark"> *</span>}
      </label>
      {control}
      {error ? (
        <div className="field-error" id={errorId}>
          {error}
        </div>
      ) : (
        column.max_length && <div className="field-hint">Не больше {column.max_length} символов</div>
      )}
    </div>
  );
}

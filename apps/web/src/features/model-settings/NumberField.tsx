type NumberFieldProps = {
  label: string;
  max?: string;
  min: string;
  onChange: (value: string) => void;
  step?: string;
  value: string;
};

export function NumberField({ label, onChange, ...inputProps }: NumberFieldProps) {
  const id = `model-${label.replace(/\s/g, "-")}`;
  return (
    <label htmlFor={id}>
      {label}
      <input id={id} onChange={(event) => onChange(event.target.value)} type="number" {...inputProps} />
    </label>
  );
}

import { useLayoutEffect, useRef, type ComponentProps } from "react";

type Props = Omit<ComponentProps<"textarea">, "value"> & {
  value: string;
};

export function AutoGrowTextarea({ onChange, value, ...props }: Props) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useLayoutEffect(() => {
    resizeToContent(textareaRef.current);
  }, [value]);

  return (
    <textarea
      {...props}
      className={["auto-grow-textarea", props.className].filter(Boolean).join(" ")}
      onChange={(event) => {
        resizeToContent(event.currentTarget);
        onChange?.(event);
      }}
      ref={textareaRef}
      rows={1}
      value={value}
    />
  );
}

function resizeToContent(textarea: HTMLTextAreaElement | null) {
  if (!textarea) return;
  textarea.style.height = "auto";
  textarea.style.height = `${textarea.scrollHeight}px`;
}

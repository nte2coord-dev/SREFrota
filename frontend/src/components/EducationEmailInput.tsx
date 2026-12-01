import { useId, type ComponentProps } from "react";
import { Input } from "@/components/ui/input";

type Props = Omit<ComponentProps<typeof Input>, "type" | "list" | "value" | "onChange"> & {
  value: string;
  onChange: (value: string) => void;
};

const EDUCATION_DOMAIN = "@educacao.mg.gov.br";

export function EducationEmailInput({ value, onChange, ...props }: Props) {
  const listId = `education-email-suggestions-${useId().replace(/:/g, "")}`;
  const separator = value.lastIndexOf("@");
  const suggestion = separator > 0
    ? `${value.slice(0, separator)}${EDUCATION_DOMAIN}`
    : "";

  return (
    <>
      <Input
        {...props}
        type="email"
        list={listId}
        autoComplete="email"
        placeholder={`nome${EDUCATION_DOMAIN}`}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      {suggestion && suggestion !== value && (
        <datalist id={listId}>
          <option value={suggestion} />
        </datalist>
      )}
    </>
  );
}

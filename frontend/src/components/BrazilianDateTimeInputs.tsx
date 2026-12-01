import { useEffect, useState, type ChangeEvent, type ComponentProps } from "react";
import { ptBR } from "date-fns/locale";
import { CalendarDays } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Calendar } from "@/components/ui/calendar";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Button } from "@/components/ui/button";

type LocalizedInputProps = Omit<ComponentProps<"input">, "type" | "value" | "onChange"> & {
  value: string;
  onChange: (value: string) => void;
};

function isoToBrazilianDate(value: string) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  return match ? `${match[3]}/${match[2]}/${match[1]}` : "";
}

function parseBrazilianDate(value: string) {
  const match = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(value);
  if (!match) return "";
  const [, dayText, monthText, yearText] = match;
  const day = Number(dayText);
  const month = Number(monthText);
  const year = Number(yearText);
  const daysInMonth = month === 2
    ? (year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0) ? 29 : 28)
    : [4, 6, 9, 11].includes(month) ? 30 : 31;
  if (month < 1 || month > 12 || day < 1 || day > daysInMonth) return "";
  return `${yearText}-${monthText}-${dayText}`;
}

function maskDate(value: string) {
  const isoDate = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (isoDate) return `${isoDate[3]}/${isoDate[2]}/${isoDate[1]}`;
  const digits = value.replace(/\D/g, "").slice(0, 8);
  if (digits.length <= 2) return digits;
  if (digits.length <= 4) return `${digits.slice(0, 2)}/${digits.slice(2)}`;
  return `${digits.slice(0, 2)}/${digits.slice(2, 4)}/${digits.slice(4)}`;
}

function maskTime(value: string) {
  const digits = value.replace(/\D/g, "").slice(0, 4);
  return digits.length <= 2 ? digits : `${digits.slice(0, 2)}:${digits.slice(2)}`;
}

export function BrazilianDateInput({ value, onChange, ...props }: LocalizedInputProps) {
  const [displayValue, setDisplayValue] = useState(() => isoToBrazilianDate(value));
  const [calendarOpen, setCalendarOpen] = useState(false);

  useEffect(() => setDisplayValue(isoToBrazilianDate(value)), [value]);

  const selectedDate = /^\d{4}-\d{2}-\d{2}$/.test(value)
    ? new Date(`${value}T12:00:00`)
    : undefined;

  const handleChange = (event: ChangeEvent<HTMLInputElement>) => {
    const next = maskDate(event.target.value);
    const isoDate = parseBrazilianDate(next);
    setDisplayValue(next);
    event.currentTarget.setCustomValidity(next && !isoDate ? "Informe uma data válida no formato DD/MM/AAAA." : "");
    onChange(isoDate);
  };

  return (
    <div className="flex">
      <Input
        {...props}
        className={`rounded-r-none ${props.className ?? ""}`}
        type="text"
        inputMode="numeric"
        autoComplete="off"
        placeholder="DD/MM/AAAA"
        maxLength={10}
        pattern="[0-9]{2}/[0-9]{2}/[0-9]{4}"
        value={displayValue}
        onChange={handleChange}
      />
      <Popover open={calendarOpen} onOpenChange={setCalendarOpen}>
        <PopoverTrigger
          render={
            <Button
              type="button"
              variant="outline"
              aria-label="Abrir calendário"
              className="h-9 rounded-l-none border-l-0 px-3"
              data-testid={props.id ? `${props.id}-calendar-button` : undefined}
            />
          }
        >
          <CalendarDays className="size-4" />
        </PopoverTrigger>
        <PopoverContent align="end" className="w-auto p-0">
          <Calendar
            mode="single"
            locale={ptBR}
            selected={selectedDate}
            onSelect={(date) => {
              if (!date) return;
              const year = date.getFullYear();
              const month = String(date.getMonth() + 1).padStart(2, "0");
              const day = String(date.getDate()).padStart(2, "0");
              const isoDate = `${year}-${month}-${day}`;
              setDisplayValue(isoToBrazilianDate(isoDate));
              onChange(isoDate);
              setCalendarOpen(false);
            }}
          />
        </PopoverContent>
      </Popover>
    </div>
  );
}

function parse24HourTime(value: string) {
  const match = /^(\d{2}):(\d{2})$/.exec(value);
  if (!match) return "";
  const hours = Number(match[1]);
  const minutes = Number(match[2]);
  return hours < 24 && minutes < 60 ? value : "";
}

export function BrazilianTimeInput({ value, onChange, ...props }: LocalizedInputProps) {
  const [displayValue, setDisplayValue] = useState(value);

  useEffect(() => setDisplayValue(value), [value]);

  const handleChange = (event: ChangeEvent<HTMLInputElement>) => {
    const next = maskTime(event.target.value);
    const time = parse24HourTime(next);
    setDisplayValue(next);
    event.currentTarget.setCustomValidity(next && !time ? "Informe um horário válido no formato 24 horas, de 00:00 a 23:59." : "");
    onChange(time);
  };

  return (
    <Input
      {...props}
      type="text"
      inputMode="numeric"
      autoComplete="off"
      placeholder="HH:MM"
      maxLength={5}
      pattern="([01][0-9]|2[0-3]):[0-5][0-9]"
      value={displayValue}
      onChange={handleChange}
    />
  );
}

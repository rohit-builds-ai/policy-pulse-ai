"use client";

import { useState } from "react";
import { Dialog, Icon, inputClass, type IconName } from "./ui";

export interface Command {
  label: string;
  icon: IconName;
  run: () => void;
}

export function CommandPalette({ open, onClose, commands }: { open: boolean; onClose: () => void; commands: Command[] }) {
  const [filter, setFilter] = useState("");
  const [active, setActive] = useState(0);
  const matches = commands.filter((c) => c.label.toLowerCase().includes(filter.trim().toLowerCase()));

  const close = () => {
    setFilter("");
    setActive(0);
    onClose();
  };
  const run = (command?: Command) => {
    if (!command) return;
    close();
    command.run();
  };

  return (
    <Dialog open={open} onClose={close} title="Go to">
      <div className="p-3">
        <input
          autoFocus
          role="combobox"
          aria-label="Find a command"
          aria-expanded
          aria-controls="command-list"
          aria-activedescendant={matches[active] ? `command-${active}` : undefined}
          value={filter}
          placeholder="Type to filter"
          onChange={(e) => {
            setFilter(e.target.value);
            setActive(0);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              const step = e.key === "ArrowDown" ? 1 : -1;
              setActive((i) => (matches.length ? (i + step + matches.length) % matches.length : 0));
            } else if (e.key === "Enter") {
              e.preventDefault();
              run(matches[active]);
            }
          }}
          className={`${inputClass} w-full`}
        />
        <ul id="command-list" role="listbox" aria-label="Commands" className="mt-2">
          {matches.map((command, i) => (
            <li
              key={command.label}
              id={`command-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseMove={() => setActive(i)}
              onClick={() => run(command)}
              className={`flex min-h-11 cursor-pointer items-center gap-3 rounded-sm px-3 text-sm ${
                i === active ? "bg-accent-soft text-accent" : "text-ink-2"
              }`}
            >
              <Icon name={command.icon} />
              {command.label}
            </li>
          ))}
        </ul>
        {matches.length === 0 ? <p className="px-3 py-4 text-sm text-muted">No command matches “{filter}”.</p> : null}
      </div>
    </Dialog>
  );
}

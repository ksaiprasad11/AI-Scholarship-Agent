import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";

export interface FieldMapping {
  field_label: string;
  value: string;
  profile_key?: string;
  missing?: boolean;
}

interface Props {
  fields: FieldMapping[];
}

export function FormPreview({ fields }: Props) {
  if (fields.length === 0) {
    return (
      <p className="text-sm text-muted-foreground italic">
        No field mappings available.
      </p>
    );
  }

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Form Field</TableHead>
          <TableHead>Value</TableHead>
          <TableHead className="w-24">Status</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {fields.map((f, i) => (
          <TableRow key={i}>
            <TableCell className="font-medium text-sm">{f.field_label}</TableCell>
            <TableCell className="text-sm text-muted-foreground max-w-xs truncate">
              {f.missing ? "—" : f.value}
            </TableCell>
            <TableCell>
              {f.missing ? (
                <Badge variant="destructive" className="text-xs">Missing</Badge>
              ) : (
                <Badge variant="secondary" className="text-xs">Ready</Badge>
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

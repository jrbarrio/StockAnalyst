/** What the server gives to write a sentence with, in place of the sentence. */
import type {Schemas} from '../api/client';

/** Each reason has only the values that it needs: `reasons.cases.json` has an example of each. */
export type Values = Required<Schemas['Values']>;
export type Reason = Schemas['Error']['reason'] | Schemas['FileProblem']['reason'];
export type Reasons = Record<Reason, (values: Values) => string>;

export type CriterionValues = Required<Schemas['CriterionValues']>;
interface CriterionTexts {
  name: (values: CriterionValues) => string;
  detail: (values: CriterionValues) => string;
  unknown: string;
}
export type Criteria = Record<Schemas['Criterion']['key'], CriterionTexts>;

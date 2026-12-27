// What the browser needs to show one exercise. Kept apart from lab.ts, which loads every topic.
export type Exercise = {
  id: string;
  title: string;
  hint: string;
  code: string;
  choices: string[];
  answer: string;
  why: string;
};

// An address in Python Lab, such as labLink("practice/read-slices/2").
export const labLink = (view = "") => `/python/${view && `#${view}`}`;

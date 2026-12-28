import "server-only";
import { notFound } from "next/navigation";
import { cache } from "react";
import { api, ApiError, type Schemas } from "./api";

async function read<T>(path: string): Promise<T> {
  try {
    return await api<T>(path);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
}

// cache() lets a page and its title share one request.
export const readCourse = cache((course: string) =>
  read<Schemas["CourseOut"]>(`/courses/${encodeURIComponent(course)}`),
);

export const readLesson = cache((course: string, lesson: string) =>
  read<Schemas["LessonOut"]>(`/courses/${encodeURIComponent(course)}/lessons/${encodeURIComponent(lesson)}`),
);

export const readReview = (course: string) =>
  read<Schemas["ReviewOut"]>(`/courses/${encodeURIComponent(course)}/review`);

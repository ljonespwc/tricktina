--
-- PostgreSQL database dump
--

-- Dumped from database version 14.5
-- Dumped by pg_dump version 14.5 (Homebrew)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: difficultylevel; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.difficultylevel AS ENUM (
    'easy',
    'medium',
    'hard'
);


ALTER TYPE public.difficultylevel OWNER TO postgres;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO postgres;

--
-- Name: categories; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.categories (
    id integer NOT NULL,
    game_id integer NOT NULL,
    name character varying(500) NOT NULL,
    answer character varying(500) NOT NULL,
    "order" integer NOT NULL,
    answer_choices json NOT NULL
);


ALTER TABLE public.categories OWNER TO postgres;

--
-- Name: categories_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.categories_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.categories_id_seq OWNER TO postgres;

--
-- Name: categories_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.categories_id_seq OWNED BY public.categories.id;


--
-- Name: category_attempts; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.category_attempts (
    id integer NOT NULL,
    session_id integer NOT NULL,
    category_id integer NOT NULL,
    is_correct boolean,
    points_earned integer,
    created_at timestamp without time zone,
    selected_answer text NOT NULL,
    attempt_number integer NOT NULL
);


ALTER TABLE public.category_attempts OWNER TO postgres;

--
-- Name: category_attempts_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.category_attempts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.category_attempts_id_seq OWNER TO postgres;

--
-- Name: category_attempts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.category_attempts_id_seq OWNED BY public.category_attempts.id;


--
-- Name: game_sessions; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.game_sessions (
    id integer NOT NULL,
    game_id integer NOT NULL,
    user_id character varying(255) NOT NULL,
    total_points integer,
    completed boolean,
    started_at timestamp without time zone,
    completed_at timestamp without time zone
);


ALTER TABLE public.game_sessions OWNER TO postgres;

--
-- Name: game_sessions_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.game_sessions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.game_sessions_id_seq OWNER TO postgres;

--
-- Name: game_sessions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.game_sessions_id_seq OWNED BY public.game_sessions.id;


--
-- Name: games; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.games (
    id integer NOT NULL,
    subject_id integer NOT NULL,
    creator_id character varying(255) NOT NULL,
    created_at timestamp without time zone,
    share_code character varying(20),
    share_type character varying(20) NOT NULL,
    original_game_id integer,
    difficulty character varying(10) NOT NULL
);


ALTER TABLE public.games OWNER TO postgres;

--
-- Name: games_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.games_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.games_id_seq OWNER TO postgres;

--
-- Name: games_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.games_id_seq OWNED BY public.games.id;


--
-- Name: magic_links; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.magic_links (
    id integer NOT NULL,
    email character varying(100) NOT NULL,
    name character varying(100) NOT NULL,
    token character varying(64) NOT NULL,
    expiry timestamp without time zone NOT NULL,
    used boolean,
    created_at timestamp without time zone
);


ALTER TABLE public.magic_links OWNER TO postgres;

--
-- Name: magic_links_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.magic_links_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.magic_links_id_seq OWNER TO postgres;

--
-- Name: magic_links_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.magic_links_id_seq OWNED BY public.magic_links.id;


--
-- Name: subjects; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.subjects (
    id integer NOT NULL,
    name character varying(100) NOT NULL,
    description text,
    created_at timestamp without time zone,
    max_attempts integer NOT NULL
);


ALTER TABLE public.subjects OWNER TO postgres;

--
-- Name: subjects_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.subjects_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.subjects_id_seq OWNER TO postgres;

--
-- Name: subjects_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.subjects_id_seq OWNED BY public.subjects.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.users (
    id character varying(255) NOT NULL,
    name character varying(100),
    email character varying(100) NOT NULL,
    profile_pic character varying(200),
    last_login timestamp without time zone,
    role character varying(50),
    auth_type character varying(20) NOT NULL
);


ALTER TABLE public.users OWNER TO postgres;

--
-- Name: categories id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.categories ALTER COLUMN id SET DEFAULT nextval('public.categories_id_seq'::regclass);


--
-- Name: category_attempts id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.category_attempts ALTER COLUMN id SET DEFAULT nextval('public.category_attempts_id_seq'::regclass);


--
-- Name: game_sessions id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.game_sessions ALTER COLUMN id SET DEFAULT nextval('public.game_sessions_id_seq'::regclass);


--
-- Name: games id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.games ALTER COLUMN id SET DEFAULT nextval('public.games_id_seq'::regclass);


--
-- Name: magic_links id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.magic_links ALTER COLUMN id SET DEFAULT nextval('public.magic_links_id_seq'::regclass);


--
-- Name: subjects id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.subjects ALTER COLUMN id SET DEFAULT nextval('public.subjects_id_seq'::regclass);


--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.alembic_version (version_num) FROM stdin;
845a98f5604c
\.


--
-- Data for Name: categories; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.categories (id, game_id, name, answer, "order", answer_choices) FROM stdin;
\.


--
-- Data for Name: category_attempts; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.category_attempts (id, session_id, category_id, is_correct, points_earned, created_at, selected_answer, attempt_number) FROM stdin;
\.


--
-- Data for Name: game_sessions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.game_sessions (id, game_id, user_id, total_points, completed, started_at, completed_at) FROM stdin;
\.


--
-- Data for Name: games; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.games (id, subject_id, creator_id, created_at, share_code, share_type, original_game_id, difficulty) FROM stdin;
\.


--
-- Data for Name: magic_links; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.magic_links (id, email, name, token, expiry, used, created_at) FROM stdin;
8	lance@trygoalzilla.com	trygoalzilla	-GcICb-_0GDrT9LBrxtydXAzvGZ_SjpGZg7h0ADq-YQ	2024-12-19 01:09:11.386005	f	2024-12-19 00:54:11.395085
7	lance@goalzilla.io	Goalzilla	8yKPfra7lBawa-jxuJUatsQoMN-6j_Nz-rp185T2YhU	2024-12-19 01:01:59.013542	t	2024-12-19 00:46:59.037251
9	lance@goalzilla.io	Lance	apBIpwE-I89lFFFrgNMBCmZd2u1Z5Y7nvc87GkEPjhU	2024-12-19 01:11:32.334451	f	2024-12-19 00:56:32.352566
10	lance@doubleup.agency	LanceDU	cfbCJd-VLPGtI9v7Q1GIOUxbN9dgD4Yz4ILnMDLAUik	2024-12-19 05:45:23.870597	t	2024-12-19 05:30:23.885276
11	lance@doubleup.agency	LanceDU	U19Nm_pbB9z2-hZBvZy7Xgrg1ZHTArwWuxwn3Uysliw	2024-12-19 05:45:24.811203	t	2024-12-19 05:30:24.814627
12	lance.jones@precisionnutrition.com	LancePN	YrRCETmgonBxvaH41v909zk9bSkasE-he-kdQIEBo0M	2024-12-19 05:52:50.670142	t	2024-12-19 05:37:50.679174
\.


--
-- Data for Name: subjects; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.subjects (id, name, description, created_at, max_attempts) FROM stdin;
\.


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.users (id, name, email, profile_pic, last_login, role, auth_type) FROM stdin;
21a78981-ddba-4510-8d4c-ff74d292f46e	Lance Jones	lance.jones@precisionnutrition.com	https://lh3.googleusercontent.com/a/ACg8ocILVLQDTwpc9EswmYHAQi4no0XSooiD_yNRDP5uR8XeqBdXRQ=s96-c	2024-12-19 16:22:59.334147	user	google
6a8576f0-15f4-497c-ae27-a6e31127489a	Lance Jones	lancecj@gmail.com	https://lh3.googleusercontent.com/a/ACg8ocKTuWKjIbCIVlF9uoLaZsjibn86tyVkNCZodjBrHM_U5BaepKI=s96-c	2024-12-20 01:21:41.30648	admin	google
28bdeccd-abbd-47e9-aa5a-1ffbd5318e95	Lance Jones	lance@doubleup.agency	https://lh3.googleusercontent.com/a/ACg8ocJomhzefQpH40ffDVgGkt4HkeqgOYjS7-Rk8Qs5_0ZUtmcCmg=s96-c	2024-12-20 23:15:47.827469	user	google
\.


--
-- Name: categories_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.categories_id_seq', 954, true);


--
-- Name: category_attempts_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.category_attempts_id_seq', 1091, true);


--
-- Name: game_sessions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.game_sessions_id_seq', 203, true);


--
-- Name: games_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.games_id_seq', 196, true);


--
-- Name: magic_links_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.magic_links_id_seq', 12, true);


--
-- Name: subjects_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.subjects_id_seq', 62, true);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: categories categories_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.categories
    ADD CONSTRAINT categories_pkey PRIMARY KEY (id);


--
-- Name: category_attempts category_attempts_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.category_attempts
    ADD CONSTRAINT category_attempts_pkey PRIMARY KEY (id);


--
-- Name: game_sessions game_sessions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.game_sessions
    ADD CONSTRAINT game_sessions_pkey PRIMARY KEY (id);


--
-- Name: games games_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.games
    ADD CONSTRAINT games_pkey PRIMARY KEY (id);


--
-- Name: games games_share_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.games
    ADD CONSTRAINT games_share_code_key UNIQUE (share_code);


--
-- Name: magic_links magic_links_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.magic_links
    ADD CONSTRAINT magic_links_pkey PRIMARY KEY (id);


--
-- Name: magic_links magic_links_token_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.magic_links
    ADD CONSTRAINT magic_links_token_key UNIQUE (token);


--
-- Name: subjects subjects_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.subjects
    ADD CONSTRAINT subjects_pkey PRIMARY KEY (id);


--
-- Name: categories unique_category_order; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.categories
    ADD CONSTRAINT unique_category_order UNIQUE (game_id, "order");


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: idx_game_user; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX idx_game_user ON public.game_sessions USING btree (game_id, user_id);


--
-- Name: idx_session_category; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX idx_session_category ON public.category_attempts USING btree (session_id, category_id);


--
-- Name: ix_game_sessions_completed; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_game_sessions_completed ON public.game_sessions USING btree (completed);


--
-- Name: categories categories_game_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.categories
    ADD CONSTRAINT categories_game_id_fkey FOREIGN KEY (game_id) REFERENCES public.games(id);


--
-- Name: category_attempts category_attempts_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.category_attempts
    ADD CONSTRAINT category_attempts_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.categories(id);


--
-- Name: category_attempts category_attempts_session_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.category_attempts
    ADD CONSTRAINT category_attempts_session_id_fkey FOREIGN KEY (session_id) REFERENCES public.game_sessions(id);


--
-- Name: game_sessions game_sessions_game_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.game_sessions
    ADD CONSTRAINT game_sessions_game_id_fkey FOREIGN KEY (game_id) REFERENCES public.games(id);


--
-- Name: game_sessions game_sessions_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.game_sessions
    ADD CONSTRAINT game_sessions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: games games_creator_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.games
    ADD CONSTRAINT games_creator_id_fkey FOREIGN KEY (creator_id) REFERENCES public.users(id);


--
-- Name: games games_original_game_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.games
    ADD CONSTRAINT games_original_game_id_fkey FOREIGN KEY (original_game_id) REFERENCES public.games(id);


--
-- Name: games games_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.games
    ADD CONSTRAINT games_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.subjects(id);


--
-- PostgreSQL database dump complete
--


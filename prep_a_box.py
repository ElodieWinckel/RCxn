from rdflib import Graph, Literal, URIRef, BNode
from rdflib.namespace import DC, DCTERMS, FOAF, RDF, RDFS, SKOS
from pathlib import Path
import re

# Load the namespaces defined in graph_loader.py
from graph_loader import (casa, cx, compcon, evid, frac, gest, lg, links, membr, olia, oliatop, rcxn, references, rsrch)

# File paths
output_cx = "Abox/cx.ttl"
output_membr = "Abox/membr.ttl"
output_references = "Abox/references.ttl"

# List of namespaces to bind
NAMESPACES = {
    "casa": casa,
    "cx": cx,
    "compcon": compcon,
    "evid": evid,
    "frac": frac,
    "gest": gest,
    "lg": lg,
    "links": links,
    "membr": membr,
    "olia": olia,
    "oliatop": oliatop,
    "rcxn": rcxn,
    "references": references,
    "rsrch": rsrch,
    "DC":DC,
    "DCTERMS":DCTERMS,
    "FOAF":FOAF,
    "RDF":RDF,
    "RDFS":RDFS,
    "SKOS":SKOS
}

def create_abox_from_submissions():
    """
    Loads all .ttl files from instance/Submissions (excluding ignored folder).
    Adds RTG members and make sure that logical relationships are part of the graph.
    Splits the graph into cx.ttl, membr.ttl, references.ttl, and saves them to Abox/.
    """

    # Create general graph, and subgraphs holders for cx, membr and references
    g = Graph()
    graph_cx = Graph()
    graph_membr = Graph()
    graph_references = Graph()

    # Load all submissions (except the folder with German constructions which are not green-lighted yet)
    base_path = Path("instance/Submissions")
    ignore_folder = Path("instance/Submissions/cc-project/FrameNet-Konstruktikon des Deutschen")
    for ttl_file in base_path.rglob("*.ttl"):
        # Skip if the file is in the ignored folder
        if ttl_file.is_relative_to(ignore_folder):
            continue
        g.parse(ttl_file, format="turtle")

    # Once we can use everything, the following lines can be used
    #for ttl_file in glob.glob("instance/Submissions/**/*.ttl", recursive=True):
    #    g.parse(ttl_file, format="turtle")

    # Bind namespaces
    for prefix, ns in NAMESPACES.items():
        g.bind(prefix, ns)
        graph_cx.bind(prefix, ns)
        graph_membr.bind(prefix, ns)
        graph_references.bind(prefix, ns)

    # Function to add a user to the graph
    def add_member(last_name, first_name, homepage):
        # Clean last name in order to obtain a valid IRI
        last_name_cleaned = last_name.replace(" ", "")
        last_name_cleaned = last_name_cleaned.replace("-", "")
        last_name_cleaned = last_name_cleaned.replace("ß", "ss")
        last_name_cleaned = last_name_cleaned.replace("á", "a")
        last_name_cleaned = last_name_cleaned.replace("ą", "a")
        last_name_cleaned = last_name_cleaned.replace("é", "e")
        last_name_cleaned = last_name_cleaned.replace("ü", "ue")

        # Create a URI for the user based on their last name
        user_uri = membr[last_name_cleaned]

        # Add RDF triples related to researcher to the graph
        g.add((user_uri, RDF.type, FOAF.Person))
        g.add((user_uri, FOAF.familyName, Literal(last_name)))
        g.add((user_uri, FOAF.givenName, Literal(first_name)))
        g.add((user_uri, FOAF.homepage, URIRef(homepage)))

    def add_contributor(last_name, first_name, project_name, homepage):
        # create member
        add_member(last_name, first_name, homepage)

        # Clean last name in order to obtain a valid IRI
        last_name_cleaned = last_name.replace(" ", "")
        last_name_cleaned = last_name_cleaned.replace("-", "")
        last_name_cleaned = last_name_cleaned.replace("ß", "ss")
        last_name_cleaned = last_name_cleaned.replace("á", "a")
        last_name_cleaned = last_name_cleaned.replace("ą", "a")
        last_name_cleaned = last_name_cleaned.replace("é", "e")
        last_name_cleaned = last_name_cleaned.replace("ü", "ue")

        # Create a URI for the user based on their last name
        user_uri = membr[last_name_cleaned]
        # Create a URI for the projects based on the last name of the researcher
        project_uri = membr[f'Project_{last_name_cleaned}']

        # Add RDF triples related to project to the graph
        g.add((project_uri, RDF.type, rsrch.Project))
        g.add((user_uri, FOAF.currentProject, project_uri))
        g.add((project_uri, rsrch.projectName, Literal(project_name, lang="en")))

    def add_supervisor(last_name_supervisor, last_name_supervisee):
        # Find IRI of supervisor
        last_name_supervisor_cleaned = last_name_supervisor.replace(" ", "")
        last_name_supervisor_cleaned = last_name_supervisor_cleaned.replace("-", "")
        last_name_supervisor_cleaned = last_name_supervisor_cleaned.replace("ß", "ss")
        last_name_supervisor_cleaned = last_name_supervisor_cleaned.replace("á", "a")
        last_name_supervisor_cleaned = last_name_supervisor_cleaned.replace("ą", "a")
        last_name_supervisor_cleaned = last_name_supervisor_cleaned.replace("é", "e")
        last_name_supervisor_cleaned = last_name_supervisor_cleaned.replace("ü", "ue")

        # Find IRI of supervisee
        last_name_supervisee_cleaned = last_name_supervisee.replace(" ", "")
        last_name_supervisee_cleaned = last_name_supervisee_cleaned.replace("-", "")
        last_name_supervisee_cleaned = last_name_supervisee_cleaned.replace("ß", "ss")
        last_name_supervisee_cleaned = last_name_supervisee_cleaned.replace("á", "a")
        last_name_supervisee_cleaned = last_name_supervisee_cleaned.replace("ą", "a")
        last_name_supervisee_cleaned = last_name_supervisee_cleaned.replace("é", "e")
        last_name_supervisee_cleaned = last_name_supervisee_cleaned.replace("ü", "ue")

        # Add triplet
        g.add((membr[last_name_supervisor_cleaned], rsrch.supervisor, membr[f'Project_{last_name_supervisee_cleaned}']))

    ################################
    # ADD RTG doctoral candidates to the graph
    #################################

    add_contributor("Alhabyan",
             "Raghad",
             "Valency, preposition governing, and phrasal verbs in Arabic and Semitic",
             "https://www.cxg.phil.fau.eu/faudir/raghad-alhabyan/")
    add_contributor("Badawi",
             "Soran",
             "Corpus-based measures of constructionhood",
             "https://www.cxg.phil.fau.eu/faudir/soran-badawi/")
    add_contributor("Bayer",
             "Nadine",
             "Differential argument marking in Arabic",
             "https://www.cxg.phil.fau.eu/person/nadine-bayer/")
    add_contributor("Benito Fernandez",
             "Elba",
             "Spanish quotative constructions in oral narratives — an Interactional Construction Grammar approach",
             "https://www.cxg.phil.fau.eu/faudir/elba-benito-fernandez/")
    add_contributor("Boos",
             "Julia",
             "Entrenchment meets literacy: How the development of reading ability affects child and adult language processing",
             "https://www.cxg.phil.fau.eu/faudir/julia-boos/")
    add_contributor("Dell'Erba",
         "Andrea",
         "Pseudo-coordination with motion verbs in the Romance Languages: a CxG-Perspective",
         "https://www.cxg.phil.fau.eu/faudir/andrea-dellerba/")
    add_contributor("Fernández Santos",
             "Sara",
             "Artificial language learning as a window to the early entrenchment of constructions",
             "https://www.cxg.phil.fau.eu/faudir/sara-fernandez-santos/")
    add_contributor("Fokashchuk",
             "Iryna",
             "Functions and cognitive semantics of prepositions in complex constructions",
             "https://www.cxg.phil.fau.eu/faudir/iryna-fokashchuk/")
    add_contributor("Führer",
             "Bastian",
             "German verbs with particles or prefixes in language change: Form, meaning, and syntax",
             "https://www.cxg.phil.fau.eu/faudir/bastian-fuhrer/")
    add_contributor("Gromadsky",
             "Dmitry",
             "Constructions in communication",
             "https://www.cxg.phil.fau.eu/faudir/dmitry-gromadsky/")
    add_contributor("Hutta",
             "Sophie",
             "Project Hutta",
             "https://www.cxg.phil.fau.eu/faudir/sophie-hutta/")
    add_contributor("Iabdounane",
             "Yassine",
             "Multimodal constructional space",
             "https://www.cxg.phil.fau.eu/faudir/yassine-iabdounane/")
    add_contributor("Immertreu",
             "Mathis",
             "Multimodal cognitive maps for cross-domain constructional networks",
             "https://www.cxg.phil.fau.eu/faudir/mathis-immertreu/")
    add_contributor("Kashigin",
             "Kyra",
             "Contrastive Construction Grammar: The interaction of argument-structure constructions and sentence-type constructions in english, Dutch and German",
             "https://www.cxg.phil.fau.eu/faudir/kyra-kashigin/")
    add_contributor("Kenanidis",
             "Panagiotis",
             "Project Kenanidis",
             "https://www.cxg.phil.fau.eu/faudir/panagiotis-kenanidis/")
    add_contributor("Keßler",
             "Florian",
             "Chinese Mathematics",
             "https://www.cxg.phil.fau.eu/faudir/florian-kesler/")
    add_contributor("Khanoub",
             "Rania",
             "Competition and change in Modern English quantifier constructions",
             "https://www.cxg.phil.fau.eu/faudir/rania-khanoub/")
    add_contributor("Kissane",
             "Hassane",
             "Form and meaning as factors in the identification and learning of constructional slots – English phrasal verbs and verb-preposition combinations",
             "https://www.cxg.phil.fau.eu/faudir/hassane-kissane/")
    add_contributor("Kligge",
             "Hendrik",
             "Representation and acquisition of agreement relations in a usage-based framework",
             "https://www.cxg.phil.fau.eu/faudir/hendrik-kligge/")
    add_contributor("Lee",
             "Dongeun",
             "Project Lee",
             "https://www.cxg.phil.fau.eu/faudir/dongeun-lee/")
    add_contributor("Makhanina",
             "Asia",
             "Representation and acquisition of idiomatic constructions in L1 and L2 learners",
             "https://www.cxg.phil.fau.eu/faudir/asia-makhanina/")
    add_contributor("Montevecchio",
             "Paolo",
             "A constructional account of Prepositions and Prepositional Phrases in Early and Late Modern English",
             "https://www.cxg.phil.fau.eu/faudir/paolo-montevecchio/")
    add_contributor("Patel",
             "Malin",
             "Corpus evidence for delineating constructions",
             "https://www.cxg.phil.fau.eu/faudir/malin-patel/")
    add_contributor("Petrenko",
             "Elizaveta",
             "Comparing constructions cross-linguistically — Connecting constructicons",
             "https://www.cxg.phil.fau.eu/faudir/elizaveta-petrenko/")
    add_contributor("Prela",
             "Leonarda",
             "Project Prela",
             "https://www.cxg.phil.fau.eu/faudir/leonarda-prela/")
    add_contributor("Ramezani",
             "Pegah",
             "Representation and processing of constructions in the brain",
             "https://www.cxg.phil.fau.eu/faudir/pegah-ramezani/")
    add_contributor("Rastegar",
             "Aria",
             "Representation and acquisition of idiomatic constructions in L1 and L2 learners",
             "https://www.cxg.phil.fau.eu/faudir/aria-rastegar/")
    add_contributor("Rohwedder",
             "Paul",
             "Project Rohwedder",
             "https://www.cxg.phil.fau.eu/faudir/paul-rohwedder/")
    add_contributor("Legouté",
             "Anne Sherley",
             "Multifunctionality in Haitian Creole: New insights from a Construction Grammar perspective",
             "https://www.cxg.phil.fau.eu/faudir/anne-sherley-legoute/")
    add_contributor("Schmechel",
             "Dennis",
             "A constructional approach to prepositions and prepositional phrases in Old English",
             "https://www.cxg.phil.fau.eu/faudir/dennis-schmechel/")
    add_contributor("Senger",
             "Lena",
             "Individual language change across the lifespan",
             "https://www.cxg.phil.fau.eu/faudir/lena-senger/")
    add_contributor("Stampfer",
             "Veronika",
             "Semantically related argument structures in the history of English",
             "https://www.cxg.phil.fau.eu/faudir/veronika-stampfer/")
    add_contributor("Trombetta",
             "Chiara",
             "Constructions beyond the sentence: text-structuring in (esp.) sixteenth-century historiographical texts",
             "https://www.cxg.phil.fau.eu/faudir/chiara-trombetta/")
    add_contributor("Tzimas",
             "Theocharis",
             "Subject-inversion throughout Early Modern English: changing relations in individual and communal constructions",
             "https://www.cxg.phil.fau.eu/faudir/theocharis-tzimas/")
    add_contributor("Weigelt",
             "Lina",
             "Project Weigelt",
             "https://www.cxg.phil.fau.eu/faudir/lina-weigelt/")
    add_contributor("Winckel",
             "Elodie",
             "Building a Research Constructicon",
             "https://www.cxg.phil.fau.eu/faudir/dr-elodie-winckel/")

    ################################
    # ADD RTG PIs to the graph
    #################################

    add_member("Dąbrowska",
               "Ewa",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-ewa-dabrowska/")
    add_supervisor("Dąbrowska","Gromadsky")
    add_supervisor("Dąbrowska", "Benito Fernández")
    add_supervisor("Dąbrowska", "Boos")
    add_supervisor("Dąbrowska", "Ramezani")
    add_supervisor("Dąbrowska", "Kligge")
    add_supervisor("Dąbrowska", "Fernández Santos")

    add_member("Edzard",
               "Lutz",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-lutz-edzard/")
    add_supervisor("Edzard", "Makhanina")
    add_supervisor("Edzard", "Alhabyan")
    add_supervisor("Edzard", "Rastegar")
    add_supervisor("Edzard", "Bayer")

    add_member("Evert",
               "Stephanie",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-stephanie-evert/")
    add_supervisor("Evert", "Badawi")
    add_supervisor("Evert", "Patel")
    add_supervisor("Evert", "Iabdounane")
    add_supervisor("Evert", "Keßler")

    add_member("Fesenmeier",
               "Ludwig",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-ludwig-fesenmeier/")
    add_supervisor("Fesenmeier", "Dell'Erba")
    add_supervisor("Fesenmeier", "Führer")
    add_supervisor("Fesenmeier", "Trombetta")

    add_member("Habermann",
               "Mechthild",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-mechthild-habermann/")
    add_supervisor("Habermann", "Weigelt")
    add_supervisor("Habermann", "Hutta")
    add_supervisor("Habermann", "Führer")
    add_supervisor("Habermann", "Fokashchuk")
    add_supervisor("Habermann", "Trombetta")

    add_member("Herbst",
               "Thomas",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-thomas-herbst/")
    add_supervisor("Herbst", "Kashigin")
    add_supervisor("Herbst", "Alhabyan")
    add_supervisor("Herbst", "Badawi")
    add_supervisor("Herbst", "Patel")
    add_supervisor("Herbst", "Kissane")
    add_supervisor("Herbst", "Bayer")
    add_supervisor("Herbst", "Stampfer")

    add_member("Jansen",
               "Silke",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-silke-jansen/")
    add_supervisor("Jansen", "Benito Fernández")
    add_supervisor("Jansen", "Legouté")

    add_member("Krauß",
               "Patrick",
               "https://www.cxg.phil.fau.eu/faudir/pd-dr-habil-patrick-krauss/")
    add_supervisor("Krauß", "Immertreu")
    add_supervisor("Krauß", "Kissane")
    add_supervisor("Krauß", "Ramezani")

    add_member("Piske",
               "Thorsten",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-thorsten-piske/")
    add_supervisor("Piske", "Makhanina")
    add_supervisor("Piske", "Dell'Erba")
    add_supervisor("Piske", "Kligge")
    add_supervisor("Piske", "Rastegar")

    add_member("Schallert",
               "Oliver",
               "https://www.germanistik.phil.fau.de/faudir/prof-dr-oliver-schallert/")
    add_supervisor("Schallert", "Hutta")

    add_member("Sommerer",
               "Lotte",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-lotte-sommerer/")
    add_supervisor("Sommerer", "Tzimas")
    add_supervisor("Sommerer", "Montevecchio")
    add_supervisor("Sommerer", "Stampfer")
    add_supervisor("Sommerer", "Khanoub")
    add_supervisor("Sommerer", "Schmechel")

    add_member("Uhrig",
               "Peter",
               "https://www.cxg.phil.fau.eu/faudir/prof-dr-peter-uhrig/")
    add_supervisor("Uhrig", "Gromadsky")
    add_supervisor("Uhrig", "Petrenko")
    add_supervisor("Uhrig", "Immertreu")
    add_supervisor("Uhrig", "Iabdounane")
    add_supervisor("Uhrig", "Fokashchuk")
    add_supervisor("Uhrig", "Rohwedder")
    add_supervisor("Uhrig", "Senger")

    ####################################################
    # Make useful inferences (e.g., for mirror links)
    ####################################################

    # If some construction uses another construction as construction element (syntactic form), then link back the second construction to the first one
    for subj, part in g.subject_objects(rcxn.hasSyntacticForm):
        # identify the IRI of the construction
        construction_uri = re.sub(r'_\d+_Form$', '', subj)
        g.add((part, links.elementOf, URIRef(construction_uri)))

    # If some construction uses another construction as construction element (stem), then link back the second construction to the first one
    for subj, part in g.subject_objects(rcxn.hasStem):
        # identify the IRI of the construction
        construction_uri = re.sub(r'_\d+_Form$', '', subj)
        g.add((part, links.elementOf, URIRef(construction_uri)))

    for mainCX in g.subjects(RDF.type, rcxn.Construction):
        # identify inheritsFrom links
        for linkedCX in g.objects(mainCX, links.inheritsFrom):
            g.add((linkedCX, links.inheritedBy, mainCX))

    for mainCX in g.subjects(RDF.type, rcxn.Construction):
        # identify inheritsFrom links
        for linkedCX in g.objects(mainCX, links.inheritedBy):
            g.add((linkedCX, links.inheritsFrom, mainCX))

    # List of all symmetrical links
    properties_to_mirror = ("sameFormSameFunction", "sameFormSimilarFunction", "sameFormDifferentFunction",
                            "similarFormSameFunction", "similarFormSimilarFunction", "similarFormDifferentFunction",
                            "differentFormSameFunction", "differentFormSimilarFunction", "differentFormDifferentFunction",
                            "CL_sameFormSameFunction", "CL_sameFormSimilarFunction", "CL_sameFormDifferentFunction",
                            "CL_similarFormSameFunction", "CL_similarFormSimilarFunction", "CL_similarFormDifferentFunction",
                            "CL_differentFormSameFunction", "CL_differentFormSimilarFunction", "CL_differentFormDifferentFunction"
                            )

    # Add symmetrical link
    for prop in properties_to_mirror:
        for subj, obj in g.subject_objects(links[prop]):
            # Add the mirrored triple
            g.add((obj, links[prop], subj))

    # If construction A has a metaphorical extension B, then B is a metaphorical extension of A
    for subj, obj in g.subject_objects(links.metaphoricalLink):
            g.add((obj, links.isMetaphoricalExtensionOf, subj))

    # If construction A uses the gesture construction B, then B is an element of A
    for subj, iri in g.subject_objects(gest.hasGesture):
            obj = g.value(subject=iri, predicate=gest.uses)
            g.add((obj, links.elementOf, subj))

    # If study A is relevant for construction B, then construction B is based on study A
    for subj, obj in g.subject_objects(evid.relevantFor):
        g.add((obj, evid.basedOnStudy, subj))

    # If X is a supervisor of project A and project B is a subproject of project A, then X is a supervisor of project B
    for project, subproject in g.subject_objects(predicate=rsrch.hasResearchQuestion):
        for supervisor_iri in g.subjects(predicate=rsrch.supervisor, object=project):
            g.add((supervisor_iri, rsrch.supervisor, subproject))

    ##################################################################################
    # Distinguish between the IRI that belong to cx.ttl, membr.ttl and references.ttl
    ##################################################################################

    def add_triples_recursively(g, graph_cx, subject):
        # Add all triplets where 'subject' is the subject
        for p, o in g.predicate_objects(subject):
            graph_cx.add((subject, p, o))
            # If the object is a blank node, recursively add its triples
            if isinstance(o, BNode):
                add_triples_recursively(g, graph_cx, o)

    # Identify triplets for cx.ttl
    # NB: For the moment, we save research data into cx. TODO: should we put them in their own Abox?
    for s, p, o in g:
        if isinstance(s, URIRef) and str(s).startswith(cx):
            add_triples_recursively(g, graph_cx, s)

    # Serialize cx.ttl
    graph_cx.serialize(destination=output_cx, format="turtle")

    # Identify triplets for membr.ttl
    for s, p, o in g:
        # Check if the subject starts with the desired prefix
        if isinstance(s, URIRef) and str(s).startswith(membr):
            graph_membr.add((s, p, o))

    # Serialize membr.ttl
    graph_membr.serialize(destination=output_membr, format="turtle")

    # Identify references and save them in a dedicated A-box
    for s, p, o in g:
        # Check if the subject starts with the desired prefix
        if isinstance(s, URIRef) and str(s).startswith(references):
            graph_references.add((s, p, o))
    # Serialize reference.ttl
    graph_references.serialize(destination=output_references, format="turtle")
\name{qmclusterR}
\alias{absolute_deviation}
\alias{read_brsccp_json}
\alias{read_brsccp_csv}
\title{Compare Energies and Read BRSCCP v1 Results}
\usage{
absolute_deviation(docked, reference)
read_brsccp_json(path)
read_brsccp_csv(main_path, shifts_path)
}
\arguments{
  \item{docked, reference}{Numeric vectors of equal length in the same units.}
  \item{path}{Path to a UTF-8 BRSCCP v1 JSON file.}
  \item{main_path, shifts_path}{Paths to the main and shifts CSV files of one run, sharing their directory and filename stem.}
}
\description{Compare energies element by element or read a version-one BRSCCP exchange file. Unversioned historical JSON is identified by its structure.}
\value{The deviation function returns absolute differences in the input units and preserves missing values. Readers return a named list containing metadata, parameters, thermodynamics and a typed shifts data frame. Missing scalar fields in the input schema must be present with null values. They yield typed missing values. The energy difference is the reported binding free energy of ligand 2 minus that of ligand 1, in kcal/mol.}
\examples{
absolute_deviation(c(2, -1), c(0, 2))
}

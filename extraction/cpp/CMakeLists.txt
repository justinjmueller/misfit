cmake_minimum_required(VERSION 3.16)
project(sbn_dq_extract LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# ROOT provides TFile/TTree/TTreeReader and the dictionary machinery.
find_package(ROOT REQUIRED COMPONENTS RIO Tree TreePlayer)

# sbnanaobj provides caf::StandardRecord and its ROOT dictionary. In a UPS/spack
# environment its headers and the libsbnanaobj_StandardRecord library are on the
# default search paths after `setup sbnanaobj ...`. Adjust the hints below if you
# build against a local checkout.
find_path(SBNANAOBJ_INCLUDE_DIR
  NAMES sbnanaobj/StandardRecord/StandardRecord.h
  HINTS $ENV{SBNANAOBJ_INC} $ENV{SBNANAOBJ_DIR}/include)
find_library(SBNANAOBJ_LIB
  NAMES sbnanaobj_StandardRecord
  HINTS $ENV{SBNANAOBJ_LIB} $ENV{SBNANAOBJ_DIR}/lib)
find_library(SBNANAOBJ_PROXY_LIB
  NAMES sbnanaobj_StandardRecordProxy
  HINTS $ENV{SBNANAOBJ_LIB} $ENV{SBNANAOBJ_DIR}/lib)

if(NOT SBNANAOBJ_INCLUDE_DIR OR NOT SBNANAOBJ_LIB OR NOT SBNANAOBJ_PROXY_LIB)
  message(FATAL_ERROR
    "sbnanaobj not found. Set up sbnanaobj (e.g. `setup sbnanaobj <version> -q <quals>`) "
    "or point SBNANAOBJ_INC / SBNANAOBJ_LIB at your build.")
endif()

# Flat-CAF support reads through caf::SRSpillProxy, whose headers live in the
# separate srproxy product (a required dependency of sbnanaobj, normally
# pulled in automatically by `setup sbnanaobj ...`). It ships no compiled
# library of its own — only headers — so no extra find_library is needed.
find_path(SRPROXY_INCLUDE_DIR
  NAMES SRProxy/BasicTypesProxy.h
  HINTS $ENV{SRPROXY_INC} $ENV{SRPROXY_DIR}/include)

if(NOT SRPROXY_INCLUDE_DIR)
  message(FATAL_ERROR
    "srproxy not found. Set up srproxy (e.g. `setup srproxy <version> -q <quals>`) "
    "or point SRPROXY_INC at your build.")
endif()

add_executable(extract_caf extract_caf.cc)
target_include_directories(extract_caf PRIVATE ${SBNANAOBJ_INCLUDE_DIR} ${SRPROXY_INCLUDE_DIR})
target_link_libraries(extract_caf PRIVATE
  ROOT::RIO ROOT::Tree ROOT::TreePlayer ${SBNANAOBJ_LIB} ${SBNANAOBJ_PROXY_LIB})
